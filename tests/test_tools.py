"""문헌 수집, 매칭, 보고서, 개인정보 검사, 생성 스크립트, Skill 구조."""
import json
import re
import shutil
import subprocess
import sys

import patients as P
import pytest
from conftest import ROOT, add, commit, git, make_repo
from medwiki import cli, literature, match, privacy, reports, wearable, wiki
from medwiki.store import Repo
from medwiki.util import MedwikiError, read_json, write_json


# ---- 문헌: 네트워크 대신 정해진 응답을 돌려주는 가짜 PubMed ----
def article(pmid, title="Iron deficiency trial", types=("Randomized Controlled Trial",), abstract="We found X.", extra=""):
    return f"""<PubmedArticle><MedlineCitation><PMID>{pmid}</PMID><Article><Journal><ISOAbbreviation>J Test</ISOAbbreviation><JournalIssue><PubDate><Year>2026</Year></PubDate></JournalIssue></Journal>
<ArticleTitle>{title}</ArticleTitle><Abstract><AbstractText>{abstract}</AbstractText></Abstract><PublicationTypeList>{''.join(f'<PublicationType>{t}</PublicationType>' for t in types)}</PublicationTypeList></Article>{extra}</MedlineCitation>
<PubmedData><ArticleIdList><ArticleId IdType="doi">10.1/{pmid}</ArticleId></ArticleIdList></PubmedData></PubmedArticle>"""


class FakePubMed:
    def __init__(self, found=(), arts=None, fail=()):
        self.found, self.arts, self.fail, self.calls = list(found), arts or {}, set(fail), []

    def __call__(self, tool, params):
        self.calls.append((tool, params))
        if tool.startswith("esearch"):
            if any(f in params["term"] for f in self.fail):
                raise MedwikiError("PubMed 요청 실패: 시험")
            ids = self.found if int(params.get("retstart", 0)) == 0 else []
            return json.dumps({"esearchresult": {"count": str(len(self.found)), "idlist": ids}}).encode()
        return ("<PubmedArticleSet>" + "".join(self.arts.get(i, article(i)) for i in params["id"].split(",") if self.arts.get(i, 1)) + "</PubmedArticleSet>").encode()


@pytest.fixture
def lib(tmp_path):
    (tmp_path / "dist").mkdir()
    shutil.copytree(ROOT / "dist", tmp_path / "dist", dirs_exist_ok=True)
    write_json(tmp_path / "literature/topics.json", {"topics": [{"id": "a", "kind": "research", "every_days": 7, "query": "iron"}, {"id": "b", "kind": "research", "every_days": 7, "query": "sleep"}, {"id": "g", "kind": "guideline", "every_days": 28, "query": "guide"}]})
    return lambda: literature.Library(tmp_path)


def test_collect_is_incremental_and_deduplicated(lib, monkeypatch):
    l = lib()
    r = l.collect(FakePubMed(["1", "2"]), "research")
    l.save()
    assert r["new"] == 2 and r["ok"] == ["a", "b"], "두 주제가 같은 논문을 찾아도 한 번만 저장한다"
    assert lib().collect(FakePubMed(["1"]), "research") == {"ok": [], "failed": [], "new": 0}, "주기가 되지 않았으면 조회하지 않는다"
    monkeypatch.setenv("MEDWIKI_NOW", "2026-06-23T03:00:00Z")
    http = FakePubMed(["2", "3"])
    l = lib()
    assert l.collect(http, "research")["new"] == 1
    assert "2026/06/12" in str(http.calls[0][1]), "마지막 성공일에서 사흘을 겹쳐 조회한다"


def test_failed_topic_fills_the_gap_next_time(lib, monkeypatch):
    l = lib()
    l.collect(FakePubMed([]), "research")
    l.save()
    monkeypatch.setenv("MEDWIKI_NOW", "2026-06-23T03:00:00Z")
    l = lib()
    r = l.collect(FakePubMed(["5"], fail=["sleep"]), "research")
    l.save()
    assert [f["topic"] for f in r["failed"]] == ["b"] and lib().state["topics"]["b"]["last_success"] == "2026-06-15"
    monkeypatch.setenv("MEDWIKI_NOW", "2026-06-30T03:00:00Z")
    http = FakePubMed([])
    lib().collect(http, "research")
    assert [c[1]["term"] for c in http.calls if "sleep" in c[1].get("term", "")] and any("2026/06/12" in str(c[1]) for c in http.calls), "실패한 기간부터 다시 조회한다"


def test_titles_are_not_conclusions(lib):
    l = lib()
    l.collect(FakePubMed(["7"]), "research")
    l.save()
    a = lib().known()["7"]
    assert a["reviewed"] is False and a["findings"] is None and "_abstract" not in a
    assert "결론을 적지 마세요" in (l.dir / "REVIEW_QUEUE.md").read_text(encoding="utf-8")


def test_retraction_and_erratum(lib):
    cited = next(iter(lib().cited()))
    ret = article(cited, types=("Journal Article", "Retracted Publication"), extra='<CommentsCorrectionsList><CommentsCorrections RefType="RetractionIn"><PMID>99</PMID></CommentsCorrections><CommentsCorrections RefType="ErratumIn"><PMID>98</PMID></CommentsCorrections></CommentsCorrectionsList>')
    l = lib()
    r = l.check_retractions(FakePubMed(arts={cited: ret}))
    l.save()
    assert r["retracted"] == [cited] and r["corrected"] == [cited]
    q = read_json(l.dir / "review-queue.json")["items"]
    assert {(i["priority"], i["reason"]) for i in q} == {(0, "인용한 논문이 철회됨"), (1, "정정 공고")}
    l = lib()
    l.check_retractions(FakePubMed(arts={cited: ret}))
    assert len(l.queue["items"]) == 2, "반복 실행해도 늘어나지 않는다"


def test_too_many_results_is_an_error():
    class Many(FakePubMed):
        def __call__(self, tool, params):
            n = int(params.get("retstart", 0))
            return json.dumps({"esearchresult": {"count": "900", "idlist": [str(i) for i in range(n, min(n + 200, 900))]}}).encode()
    with pytest.raises(MedwikiError, match="한도"):
        literature.esearch(Many(), "x", "2026-01-01", "2026-02-01")


def test_verify_quotes_against_abstract(lib):
    l = lib()
    res = l.verify_quotes(FakePubMed(arts={}))
    ab = [x for x in res if x["status"] == "FAIL"]
    assert res and all(x["status"] in ("FAIL", "UNVERIFIED") for x in res) and all(x["status"] != "PASS" for x in ab), "가짜 초록에는 근거 문장이 없으므로 통과하면 안 된다"


def test_topics_are_general():
    ts = read_json(ROOT / "literature/topics.json")["topics"]
    assert len({t["id"] for t in ts}) == len(ts) and {t["kind"] for t in ts} == {"research", "guideline"}


# ---- 병원·의료진 ----
V = {"status": "verified", "method": "official_page_opened", "checked_on": "2026-06-01", "evidence_urls": ["https://example.org/doc"]}
N = {"status": "needs_check", "method": "search_snippet", "checked_on": "2026-06-01", "evidence_urls": ["https://example.org/s"]}


def reg(*docs):
    h = lambda i, n: {"id": i, "name": n, "aliases": [], "region": "서울", "url": "https://example.org", "centers": [], "tests": [{"name": "기립경검사", "status": "verified"}], "verification": V}
    base = {"hospital_id": "h1", "department": "순환기내과", "position": "교수", "papers": [], "affiliation": {"status": "current"}, "first_visit": {"status": "unknown"}, "restrictions": None, "official_url": "https://example.org", "uncertain": [], "verification": V}
    return {"hospitals": [h("h1", "가상병원"), h("h2", "다른병원")], "doctors": [{**base, "id": f"d{n}", **d} for n, d in enumerate(docs)], "devices": []}


INDEX = read_json(ROOT / "dist/index.json")
Q = "일어설 때 어지럽고 심장이 빨리 뛰는 증상"


def test_match_uses_official_focus_only():
    r = reg({"name": "가상의사가", "official_focus": ["부정맥", "실신"]}, {"name": "가상의사나", "official_focus": ["판막질환"], "papers": [{"pmid": "1", "title": "Postural tachycardia syndrome"}]},
            {"name": "가상의사다", "official_focus": ["부정맥"], "verification": N}, {"name": "가상의사라", "official_focus": ["부정맥"], "affiliation": {"status": "moved", "note": "다른병원으로 옮김"}},
            {"name": "가상의사마", "official_focus": ["부정맥"], "verification": {**V, "checked_on": "2025-06-01"}})
    m = match.match(r, INDEX, Q, ["가상병원"])
    assert [i["doctor"] for i in m["recommended"]] == ["가상의사가"]
    assert {i["doctor"] for i in m["needs_check"]} == {"가상의사다", "가상의사마"}, "발췌만 본 사람과 확인한 지 오래된 사람은 추천하지 않는다"
    # 28 소속 변경, 29 논문과 진료 분야 불일치
    assert {i["doctor"]: i["why"] for i in m["excluded"]}.keys() == {"가상의사나", "가상의사라"}
    assert all(i["unconfirmed"] and i["official_url"] and i["checked_on"] for i in m["recommended"])


def test_same_name_and_unknown_hospital():
    m = match.match(reg({"name": "동명이인", "official_focus": ["부정맥"]}, {"name": "동명이인", "official_focus": ["부정맥"], "hospital_id": "h2"}), INDEX, Q, ["가상병원", "없는병원"])
    assert any("같은 이름" in x for x in m["recommended"][0]["unconfirmed"]) and m["unknown_hospitals"] == ["없는병원"]


def test_registry_entries_are_honest():
    r = read_json(ROOT / "dist/registry.json")
    for x in r["hospitals"] + r["doctors"] + r["devices"]:
        v = x["verification"]
        assert v["status"] in ("verified", "needs_check")
        assert (v["method"] == "official_page_opened") == (v["status"] == "verified"), x["id"]
        assert v["evidence_urls"] and v["checked_on"], x["id"]


# ---- 보고서 ----
def test_visit_report_fits_one_page_even_when_full(p02):
    evs = [P.ev("symptom_episode", f"증상 {n}", "patient_experience", {"occurred": f"2026-05-{n + 1:02d}"}, {"name": f"가상 증상 {n}", "duration": "두 시간쯤", "triggers": "오래 서 있은 뒤에 심해졌다가 앉으면 나아짐", "severity_0_10": 6}, "여러 증상이 있었어요") for n in range(20)]
    evs += [P.ev("medication", f"약{n}", "patient_experience", {"occurred": "2026-05-01"}, {"name": f"가상약{n} 10밀리그램", "action": "start", "dose": "10 mg", "frequency": "하루 두 번 식후"}, "여러 증상이 있었어요") for n in range(12)]
    evs += [P.lab(f"가상검사{n}", str(n + 1), "mg/L", "여러 증상이 있었어요", "2026-05-02", P.NURI) for n in range(15)]
    for e in evs[-15:]:
        e["source"]["quote"] = " ".join(f"{n + 1} mg/L" for n in range(15))
    add(p02, {"sources": [P.talk("여러 증상이 있었어요 " + " ".join(f"{n + 1} mg/L" for n in range(15)), "많은 기록")], "events": evs})
    r = reports.write_visit(p02, p02.root / "reports", pdf=bool(reports.chromium()), purpose="여러 증상의 평가", questions=["질문 " * 12] * 6)
    assert r["one_page"]["status"] == ("PASS" if reports.chromium() else "UNVERIFIED"), r["one_page"]
    assert r["omitted"] and "지면상 줄인 항목" in open(r["markdown"], encoding="utf-8").read()


def test_no_browser_means_unverified(p02, monkeypatch):
    monkeypatch.setattr(reports, "chromium", lambda: None)
    assert reports.write_visit(p02, p02.root / "reports", purpose="x")["one_page"]["status"] == "UNVERIFIED"


def test_report_escapes_html_and_hides_hypotheses(p02):
    r = reports.write_visit(p02, p02.root / "reports", pdf=False, purpose="<script>alert(1)</script>")
    h = open(r["html"], encoding="utf-8").read()
    assert "<script>" not in h and "가설" not in h


def test_unchecked_values_are_marked(repo):
    b = {"sources": [P.doc("p01-checkup-2026.txt", "결과지", P.GARAM, "2026-03-05")], "events": [P.lab("CRP", "12.0", "mg/L", "CRP 12.0 mg/L", "2026-03-05", P.GARAM)]}
    del b["sources"][0]["file"]
    add(repo, b)
    r = reports.write_visit(repo, repo.root / "reports", pdf=False, purpose="x")
    assert r["unverified_values"] == 1 and "대조가 끝나지 않았습니다" in open(r["markdown"], encoding="utf-8").read()


def test_wiki_is_regenerated(p02):
    assert wiki.build(p02) and not wiki.build(p02, True)
    (p02.root / "wiki/labs.md").write_text("손으로 고침", encoding="utf-8")
    assert wiki.build(p02, True) == ["labs.md"]
    assert "본인 경험" in (p02.root / "wiki/timeline.md").read_text(encoding="utf-8")


# ---- 웨어러블 ----
def test_apple_health(tmp_path):
    rec = lambda t, u, v, s: f'<Record type="HKQuantityTypeIdentifier{t}" sourceName="{s}" unit="{u}" value="{v}" startDate="2026-05-01 08:00:00 +0900"/>'
    x = tmp_path / "a.xml"
    x.write_text("<HealthData>" + rec("HeartRate", "count/min", 60, "홍길동의 Apple Watch") + rec("HeartRate", "count/min", 80, "홍길동의 Apple Watch") + rec("StepCount", "count", 100, "홍길동의 iPhone") + rec("StepCount", "count", 90, "홍길동의 Apple Watch") + rec("BodyMass", "lb", 150, "저울") + "<Electrocardiogram/></HealthData>", encoding="utf-8")
    r = wearable.summarize(x)
    hr = next(i for i in r["rows"] if i["metric"] == "heart_rate")
    assert (hr["value"], hr["count"]) == (70.0, 2) and r["ecg_records"] == 1 and r["skipped"]
    assert len([i for i in r["rows"] if i["metric"] == "steps"]) == 2, "기기끼리 걸음 수를 더하지 않는다"
    assert "홍길동" not in json.dumps(r, ensure_ascii=False)
    x.write_text('<!DOCTYPE x [<!ENTITY a "b">]><HealthData/>', encoding="utf-8")
    with pytest.raises(MedwikiError):
        wearable.summarize(x)


# ---- 개인정보 ----
SECRETS = ["900101-1234567", "010-1234-5678", "someone@mail.example.net", "등록번호: 12345678", "ghp_" + "a" * 36]  # synthetic-pii-ok


@pytest.mark.parametrize("s", SECRETS)
def test_history_scan_finds_deleted_secret(tmp_path, s):
    git(tmp_path, "init", "-q")
    (tmp_path / "a.txt").write_text(s, encoding="utf-8")
    commit(tmp_path)
    (tmp_path / "a.txt").write_text("지움", encoding="utf-8")
    commit(tmp_path)
    assert all(f.status == "PASS" for f in privacy.scan_tree(tmp_path))
    fs = privacy.scan_history(tmp_path)
    assert any(f.status == "FAIL" for f in fs) and s not in str(fs), "찾은 값은 출력하지 않는다"


def test_private_terms_and_commit_message(tmp_path, monkeypatch):
    t = tmp_path / "terms"
    t.write_text("비밀이름\n", encoding="utf-8")
    monkeypatch.setenv("MEDWIKI_PRIVATE_TERMS", str(t))
    r = tmp_path / "r"
    r.mkdir()
    git(r, "init", "-q")
    git(r, "commit", "-qm", "비밀이름 추가", "--allow-empty")
    assert any("커밋 정보" in f.message for f in privacy.scan_history(r))


def test_shallow_or_missing_history_is_unverified(tmp_path):
    assert [f.status for f in privacy.scan_history(tmp_path)] == ["UNVERIFIED"]


def test_personal_structure_in_public_repo_fails(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/new_personal_repo.py").write_text("", encoding="utf-8")
    (tmp_path / "records").mkdir()
    (tmp_path / "records/ledger.jsonl").write_text("{}\n", encoding="utf-8")
    assert sum(f.status == "FAIL" for f in privacy.scan_tree(tmp_path)) == 2


def test_safe_query():
    q, rm = privacy.safe_query("38세 아내가 2026년 3월 5일 가상대학교병원에서 잰 심박수 104 bpm 기립빈맥")
    assert "기립빈맥" in q and rm and not re.search(r"38|아내|2026|병원|104", q)


# ---- 생성 스크립트 ----
def new(*a):
    return subprocess.run([sys.executable, str(ROOT / "scripts/new_personal_repo.py"), *map(str, a)], capture_output=True, text=True)


def test_new_repo_never_overwrites(tmp_path):
    out = tmp_path / "x"
    out.mkdir()
    (out / "README.md").write_text("내 글", encoding="utf-8")
    assert new("--patient-id", "person-a", "--out", out).returncode == 0
    assert (out / "README.md").read_text(encoding="utf-8") == "내 글"
    snap = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert new("--patient-id", "person-a", "--out", out).returncode == 0
    assert snap == {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert new("--patient-id", "person-b", "--out", out).returncode != 0, "다른 환자의 저장소에 섞지 않는다"
    for need in ("AGENTS.md", "CLAUDE.md", "GEMINI.md", ".gitignore", "tools/medwiki/cli.py", "skills/_common/RULES.md", "records/ledger.jsonl", "docs/DATA_MODEL.md", ".claude/skills/visit-preparation/SKILL.md"):
        assert (out / need).exists(), need
    assert "{{" not in "".join(p.read_text(encoding="utf-8") for p in out.glob("*.*") if p.is_file())


@pytest.mark.parametrize("pid", ["홍길동", "A B", "", "x" * 40])
def test_new_repo_rejects_names(tmp_path, pid):
    assert new("--patient-id", pid, "--out", tmp_path / "y").returncode != 0 and not (tmp_path / "y").exists()


def test_new_repo_refuses_public_location():
    assert new("--patient-id", "person-a", "--out", ROOT / "zzz").returncode != 0 and not (ROOT / "zzz").exists()


def test_upgrade_keeps_local_edits(tmp_path):
    out = tmp_path / "x"
    new("--patient-id", "person-a", "--out", out)
    st = read_json(out / "tools/installed.json")
    (out / "tools/medwiki/triage.py").write_text("# 옛 판\n", encoding="utf-8")
    from medwiki.util import sha256
    st["files"]["tools/medwiki/triage.py"] = sha256("# 옛 판\n")
    write_json(out / "tools/installed.json", st)
    (out / "skills/ROUTING.md").write_text("내가 고침", encoding="utf-8")
    ledger = (out / "records/ledger.jsonl").read_bytes()
    r = json.loads(new("--upgrade", "--out", out).stdout)
    assert r["updated"] == 1 and r["kept_local_edits"] == ["skills/ROUTING.md"]
    assert (out / "tools/medwiki/triage.py").read_bytes() == (ROOT / "src/medwiki/triage.py").read_bytes()
    assert (out / "skills/ROUTING.md").read_text(encoding="utf-8") == "내가 고침" and (out / "records/ledger.jsonl").read_bytes() == ledger


# ---- 지침과 Skill ----
SKILLS = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))
SECTIONS = ["목적", "사용 조건", "필요한 입력", "참고할 데이터", "실행 순서", "활용할 프로그램", "검증 규칙", "오류 처리", "출력 규격", "완료 조건", "사용 예시"]


def test_there_are_35_skills():
    assert len(SKILLS) == 35


@pytest.mark.parametrize("d", SKILLS, ids=lambda d: d.name)
def test_skill_is_complete(d):
    t = (d / "SKILL.md").read_text(encoding="utf-8")
    assert re.match(rf"---\nname: {d.name}\ndescription: .{{15,}}\n---\n", t)
    parts = dict(zip(re.findall(r"^## (.+)$", t, re.M), re.split(r"^## .+$", t, flags=re.M)[1:]))
    assert list(parts) == SECTIONS and all(len(x.strip()) > 3 for x in parts.values())
    parser = cli.build_parser()
    for cmd in re.findall(r"`medwiki ([a-z-]+)", t):
        assert cmd in parser._subparsers._group_actions[0].choices, f"없는 명령 {cmd}"
    for f in re.findall(r"`(scripts/[\w.]+|docs/[\w.]+)`", t):
        assert (ROOT / f).exists(), f"없는 파일 {f}"
    for s in re.findall(r"\b([a-z]+(?:-[a-z]+)+)(?:으로|로|를|을)", t):
        assert (ROOT / "skills" / s).exists() or s not in {x.name for x in SKILLS}


def test_routing_covers_every_skill():
    t = (ROOT / "skills/ROUTING.md").read_text(encoding="utf-8") + (ROOT / "skills/_common/RULES.md").read_text(encoding="utf-8")
    assert [d.name for d in SKILLS if d.name not in t] == []
    from medwiki.retrieve import INTENTS
    assert {s for _, _, sk in INTENTS for s in sk} <= {d.name for d in SKILLS}


def test_local_links_in_documents_exist():
    bad = []
    for p in ROOT.rglob("*.md"):
        rel = p.relative_to(ROOT).as_posix()
        if ".git/" in rel or rel.startswith((".claude", ".agents", "templates/", "formal/.lake")) or ".pytest_cache" in rel:
            continue
        for link in re.findall(r"\]\((?!https?:|#|mailto:)([^)\s#]+)", p.read_text(encoding="utf-8")):
            if not (p.parent / link).exists():
                bad.append(f"{rel}: {link}")
    assert not bad


# ---- 명령줄 ----
def test_cli_round(p02, run):
    for a in (["status"], ["validate"], ["validate", "--quiet"], ["missing"], ["summary", "--from", "2026-05"], ["compare", "--test", "혈색소"], ["criteria"], ["criteria", "pots-hrs-2015", "--fact", "frequent_orthostatic_symptoms=true"],
              ["ask", "약 정리해 줘"], ["wiki"], ["hypothesis", "list"], ["hypothesis", "recheck"], ["med-effect", "철분약"], ["chart", "--test", "페리틴", "--out", p02.root / "reports/a.svg"], ["prove"], ["triage", "어지러워"], ["safe-query", "어지럼"], ["knowledge", "sync", "--from", ROOT], ["knowledge", "status"], ["knowledge", "search", "어지럼"], ["knowledge", "show", "iron-deficiency"], ["show", p02.events()[0]["id"]]):
        code, out = run(p02, *a)
        assert code == 0 and out.strip(), (a, out)
    assert run(p02, "criteria", "pots-hrs-2015", "--fact", "frequent_orthostatic_symptoms=모름")[0] == 1
    assert run(p02, "knowledge", "show", "../../patient")[0] == 1
    assert run(p02, "show", "evt-ffffffffffff")[0] == 1


def test_quiet_validation_prints_no_medical_text(p02, run):
    out = run(p02, "validate", "--quiet")[1]
    assert not any(w in out for w in ("철분", "혈색소", "어지럼", "evt-"))


def test_cli_without_repo(tmp_path, monkeypatch, run):
    monkeypatch.chdir(tmp_path)
    assert run(None, "status")[0] == 1
    assert run(None, "match", "두근거림", "--knowledge", ROOT)[0] == 0


# ---- 산출물 ----
def test_built_files_are_current():
    pytest.importorskip("yaml")
    assert subprocess.run([sys.executable, "scripts/build_index.py", "--check"], cwd=ROOT).returncode == 0


def test_every_verified_claim_has_a_quote():
    for p in (ROOT / "dist/docs").glob("*.json"):
        d = read_json(p)
        assert d["review"]["status"] != "human_reviewed" or d["review"]["reviewer"], p.name
        for c in d["claims"]:
            assert c["status"] != "verified" or (c["pmid"] and len(c["quote"]) >= 25 and c["where"]), (p.name, c["id"])


def test_personal_repo_runs_with_its_own_copy(tmp_path):
    r = make_repo(tmp_path / "r", "person-a")
    out = subprocess.run([sys.executable, "-m", "medwiki", "status"], cwd=r.root, env={"PYTHONPATH": "tools", "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
    assert out.returncode == 0 and '"person-a"' in out.stdout
    assert Repo(r.root).config["medical_wiki"]["repository"] == "example/medical-wiki"


def test_cli_write_path(repo, run, tmp_path):
    """결과지 → 초안 → 추가 → 정정안 → 보고서까지 명령줄로."""
    src, batch = P.HERE / "p01-checkup-2026.txt", tmp_path / "b.json"
    assert run(repo, "extract", src, "--title", "결과지", "--institution", P.GARAM, "--date", "collected=2026-03-05", "--matched", "합성", "--out", batch)[0] == 0
    n = len(repo.entries)
    assert run(repo, "add", "--file", batch, "--dry-run")[0] == 0 and len(Repo(repo.root).entries) == n
    assert run(repo, "add", "--file", batch)[0] == 0 and len(Repo(repo.root).entries) == n + 12
    commit(repo.root)
    more, change = tmp_path / "c.json", tmp_path / "change.json"
    more.write_text(json.dumps({"sources": [P.talk("커피를 줄였어요")], "events": [P.ev("lifestyle", "커피 줄임", "patient_experience", {"unknown": True}, {}, "커피를 줄였어요")]}, ensure_ascii=False), encoding="utf-8")
    assert run(repo, "propose", "--file", more, "--reason", "추가", "--out", change)[0] == 0
    assert run(repo, "apply", "--file", change, "--dry-run")[0] == 0 and run(repo, "apply", "--file", change)[0] == 0
    assert len(Repo(repo.root).entries) == n + 14
    assert run(repo, "report", "--purpose", "상담", "--no-pdf")[0] == 0 and run(repo, "handoff", "--question", "콜레스테롤")[0] == 0
    bad = json.loads(batch.read_text(encoding="utf-8"))
    bad["events"][0]["data"]["value"] = "999"
    more.write_text(json.dumps(bad), encoding="utf-8")
    assert run(repo, "add", "--file", more)[0] == 1, "막힌 입력은 종료 코드로도 알 수 있어야 한다"
    assert run(None, "privacy", repo.root)[0] in (0, 1)
