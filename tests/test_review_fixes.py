"""자체 코드 리뷰에서 찾은 결함이 다시 생기지 않는지 확인한다."""
import json
import subprocess

import patients as P
import pytest
from conftest import ROOT, add, make_repo

from medwiki import cli, intake, knowledge, literature, privacy, retrieve, validate, wearable
from medwiki.store import Repo
from medwiki.util import MedwikiError, read_json, write_json


def test_names_starting_with_digits_and_text_results_are_not_dropped():
    rows, unsure = intake.draft_from_text(["25-OH 비타민 D 18.2 ng/mL 30-100\n3 혈색소 13.1 g/dL 12-16\n요단백 음성\nHBsAg Negative\n검사일 2026-03-05\n"])
    assert [(r["data"]["test_key"], r["data"]["value"]) for r in rows] == [("vitamin_d", "18.2"), ("hemoglobin", "13.1")]
    assert len(unsure) == 2 and all("직접" in u for u in unsure)


def test_bad_source_id_cannot_write_outside_originals(repo, tmp_path):
    f = tmp_path / "x.txt"
    f.write_text("혈색소 13.1 g/dL")
    res = intake.add(repo, {"sources": [{"id": "src-../../../escaped", "file": str(f), "title": "합성"}], "events": []}, "t")
    assert res["blocked"] and not res["written"]
    assert not list(tmp_path.rglob("escaped*"))


def test_retracted_event_can_be_restored_by_a_new_event(repo):
    ev = {"type": "allergy", "title": "땅콩", "assertion": "patient_experience", "dates": {"unknown": True}, "source": {"id": "@1", "quote": "땅콩 알레르기"}, "data": {"substance": "땅콩", "status": "present"}}
    src = {"ref": "@1", "title": "합성 대화", "kind": "conversation", "text": "땅콩 알레르기", "patient_check": {"result": "matched"}}
    eid = add(repo, {"sources": [src], "events": [ev]})["added"][0]
    repo.append([("retract", {"event_id": eid, "reason": "잘못 철회함"})], "t")
    r = intake.add(repo, {"sources": [src], "events": [ev]}, "t")
    assert not r["added"] and "supersedes" in r["skipped"][-1]["why"]
    add(repo, {"sources": [src], "events": [ev | {"supersedes": [eid], "change_reason": "철회가 잘못이었음"}]})
    assert [e["data"]["substance"] for e in repo.events("allergy")] == ["땅콩"] and validate.run(repo)["overall"] != "FAIL"


def test_docs_removed_upstream_or_damaged_are_not_used(p02):
    knowledge.sync(p02, ROOT)
    docs = knowledge.cached_docs(p02)
    assert len(docs) > 2
    a, b = docs[0]["id"], docs[1]["id"]
    lock = read_json(p02.root / "knowledge.lock.json")
    lock["docs"] = [d for d in lock["docs"] if d["id"] != a]
    write_json(p02.root / "knowledge.lock.json", lock)
    (p02.root / f"knowledge-cache/{b}.json").write_text("{}")
    left = {d["id"] for d in knowledge.cached_docs(p02)}
    assert not {a, b} & left and len(left) == len(docs) - 2


def test_missing_consent_is_reported(tmp_path):
    r = make_repo(tmp_path / "r", "synthetic-p09")
    add(r, P.P01_BASIC)
    cfg = read_json(r.root / "patient.json")
    cfg["consent"]["confirmed"] = False
    write_json(r.root / "patient.json", cfg)
    f = [x for x in validate.run(Repo(r.root), only=["13-privacy"])["findings"] if "동의" in x["message"]]
    assert [x["status"] for x in f] == ["WARNING"]


@pytest.mark.parametrize("ref", ["--upload-pack=x", "", "a b"])
def test_unsafe_ref_is_refused(ref):
    with pytest.raises(MedwikiError):
        knowledge.GithubSource("example/medical-wiki", ref)


def test_commit_lookup_asks_for_the_exact_branch(monkeypatch):
    seen = {}

    def fake(cmd, **k):
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 0, "a" * 40 + "\trefs/heads/main\n", "")
    monkeypatch.setattr(knowledge.subprocess, "run", fake)
    assert knowledge.GithubSource("example/medical-wiki").commit() == "a" * 40
    assert "main" not in seen["cmd"] and "refs/heads/main" in seen["cmd"], "'main'만 넘기면 x/main 브랜치와도 맞는다"


def test_long_gap_in_collection_is_split_into_windows():
    class Busy:
        """날마다 40건씩 색인되는 가짜 PubMed."""
        def __call__(self, tool, p):
            from datetime import date
            a, b = (date.fromisoformat(p[k].replace("/", "-")).toordinal() for k in ("mindate", "maxdate"))
            ids = [f"{d}{i:02d}" for d in range(a, b + 1) for i in range(40)]
            return json.dumps({"esearchresult": {"count": str(len(ids)), "idlist": ids[p["retstart"]:p["retstart"] + 200]}}).encode()
    got = literature.esearch(Busy(), "x", "2026-01-01", "2026-03-31")
    assert len(got) == len(set(got)) == 90 * 40


def test_blood_pressure_inside_correlation_is_counted_once(tmp_path):
    rec = '<Record type="HKQuantityTypeIdentifierBloodPressureSystolic" sourceName="w" unit="mmHg" startDate="2026-03-01 08:00:00 +0900" value="{}"/>'
    f = tmp_path / "export.xml"
    f.write_text("<HealthData>" + rec.format(120) + '<Correlation type="x">' + rec.format(120) + "</Correlation>" + rec.format(130) + "</HealthData>")
    assert [(r["count"], r["value"]) for r in wearable.summarize(f)["rows"]] == [(2, 125.0)]


def test_history_scan_reads_file_names(tmp_path, monkeypatch):
    t = tmp_path / "terms.txt"
    t.write_text("비밀이름\n")
    root = tmp_path / "g"
    root.mkdir()
    g = lambda *a: subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *a], check=True, capture_output=True)
    g("init", "-q")
    (root / "비밀이름.bin").write_bytes(b"\0\xff")
    g("-c", "core.quotepath=false", "add", "-A"); g("commit", "-qm", "x")
    g("rm", "-q", "비밀이름.bin"); g("commit", "-qm", "y")
    monkeypatch.setenv("MEDWIKI_PRIVATE_TERMS", str(t))
    assert any(f.status == "FAIL" for f in privacy.scan_history(root))


REG = {"devices": [{"id": "x-100", "name": "가상 혈압계", "aliases": ["가상혈압계"], "models": ["X-100"], "manufacturer": "가상", "category": "혈압계", "limits": ["합성"], "verification": {"status": "needs_check"}}]}


def test_device_lookup_separates_exact_model_from_similar_name():
    assert knowledge.find_device(REG, {"name": "가상 혈압계", "model": "X-100"})[0]["match"] == "모델 일치"
    assert "확인 필요" in knowledge.find_device(REG, {"name": "가상 혈압계"})[0]["match"]
    assert knowledge.find_device(REG, {"name": "다른 기계"}) == []


def test_devices_without_a_name_stay_unknown(p02):
    rows = retrieve.devices(p02, p02.events("test_result"), REG)
    assert any(x["device"] == "장비 미상" and x["public_info"] == [] for x in rows)


def test_match_needs_a_registry(p02, capsys):
    assert cli.main(["--repo", str(p02.root), "match", "두근거림"]) == 1
    assert "knowledge sync" in capsys.readouterr().err
