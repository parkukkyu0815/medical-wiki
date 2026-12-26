"""추가 전용 원장."""
import json

import patients as P
import pytest
from conftest import add, commit
from hypothesis import given, settings, strategies as st
from medwiki import intake, validate
from medwiki.store import GENESIS, Repo, event_id
from medwiki.util import MedwikiError, canonical


def layer(r, key):
    return next(x for x in validate.run(r)["layers"] if x["layer"] == key)


def test_append_and_chain(repo):
    assert repo.head == GENESIS
    add(repo, P.P01_BASIC)
    first = repo.path.read_bytes()
    add(repo, P.P01_CLINIC)
    assert repo.path.read_bytes().startswith(first)
    assert [e["seq"] for e in repo.entries] == list(range(1, len(repo.entries) + 1)) and not repo.problems


def tamper(repo, fn):
    lines = repo.path.read_text(encoding="utf-8").splitlines()
    repo.path.write_text("\n".join(fn(lines)) + "\n", encoding="utf-8")
    return Repo(repo.root)


@pytest.mark.parametrize("name,fn", [
    ("값 바꾸기", lambda ls: [l.replace('"6.4"', '"5.4"') for l in ls]),
    ("줄 지우기", lambda ls: ls[:2] + ls[3:]),
    ("순서 바꾸기", lambda ls: [ls[1], ls[0], *ls[2:]]),
    ("깨진 줄", lambda ls: ls + ["{"]),
])
def test_tampering_is_detected(repo, name, fn):
    add(repo, P.P01_BASIC), add(repo, P.P01_CLINIC)
    r = tamper(repo, fn)
    assert r.problems and layer(r, "01-structure")["status"] == "FAIL"
    with pytest.raises(MedwikiError):
        r.append([("retract", {"event_id": "evt-000000000000", "reason": "x"})], "t")


def test_truncated_tail_is_caught_by_git(repo):
    """마지막 줄만 지우면 해시 사슬은 멀쩡하다. 이전 커밋과 견줘야 드러난다."""
    add(repo, P.P01_BASIC)
    commit(repo.root)
    r = tamper(repo, lambda ls: ls[:-1])
    assert not r.problems and layer(r, "01-structure")["status"] == "FAIL"


def test_correction_keeps_the_old_event(repo, run):
    b = json.loads(json.dumps(P.P01_CLINIC))
    crp = b["events"][2]
    add(repo, b)
    old = next(e for e in repo.events() if e["title"] == "CRP")
    fix = {**crp, "source": {**crp["source"], "id": old["source"]["id"]}, "data": {**crp["data"], "specimen": "혈청"}, "supersedes": [old["id"]], "change_reason": "검체를 빠뜨림"}
    new = add(repo, {"events": [fix]})["added"][0]
    assert repo.state(old["id"]) == "superseded" and repo.state(new) == "active"
    assert [e["id"] for e in repo.history(new)] == [old["id"], new]
    assert old["id"] in repo.all_events and old["id"] not in {e["id"] for e in repo.events()}
    # 정정을 철회하면 이전 기록이 되살아난다
    run(repo, "retract", new, "--reason", "정정이 잘못됨")
    assert Repo(repo.root).state(old["id"]) == "active"


def test_correction_without_reason_is_refused(repo):
    add(repo, P.P01_BASIC)
    e = repo.events("allergy")[0]
    bad = {k: e[k] for k in ("type", "title", "assertion", "dates", "source")} | {"data": {"substance": "약물", "status": "present"}, "supersedes": [e["id"]]}
    assert intake.add(repo, {"events": [bad]}, "t")["blocked"]


def test_double_correction_is_refused(repo):
    add(repo, P.P01_BASIC)
    e = repo.events("allergy")[0]
    mk = lambda s: {k: e[k] for k in ("type", "title", "assertion", "dates", "source")} | {"data": {"substance": s, "status": "present"}, "supersedes": [e["id"]], "change_reason": "다시 확인"}
    add(repo, {"events": [mk("페니실린")]})
    assert intake.add(repo, {"events": [mk("설파제")]}, "t")["blocked"]


def test_same_fact_from_other_document_is_one_event():
    e = {"patient_id": "p1", "type": "test_result", "assertion": "device_measurement", "dates": {"collected": "2026-01-01"}, "data": {"name": "CRP", "value": "1"}, "title": "a", "source": {"id": "src-aaa"}}
    assert event_id(e) == event_id({**e, "title": "b", "source": {"id": "src-bbb"}, "note": "메모"})
    assert event_id(e) != event_id({**e, "data": {"name": "CRP", "value": "1.0"}})


@settings(max_examples=30, deadline=None)
@given(st.lists(st.text(min_size=1, max_size=20), min_size=1, max_size=5))
def test_canonical_roundtrip(xs):
    assert json.loads(canonical(xs)) == xs


def test_not_a_personal_repo(tmp_path):
    with pytest.raises(MedwikiError):
        Repo(tmp_path)
