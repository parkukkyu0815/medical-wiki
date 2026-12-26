"""병원 목록 수집기와 실제 등록 자료. 네트워크를 쓰지 않는다."""
import importlib.util
import json
from pathlib import Path

import pytest

from medwiki import knowledge, match

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("collect_registry", ROOT / "scripts/collect_registry.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
REG = json.loads((ROOT / "dist/registry.json").read_text(encoding="utf-8"))
INDEX = json.loads((ROOT / "dist/index.json").read_text(encoding="utf-8"))


def test_focus_is_split_outside_parentheses_only():
    assert C.split_focus("부정맥(심방세동, 서맥), 실신,  부정맥(심방세동, 서맥)") == ["부정맥(심방세동, 서맥)", "실신"]


def test_booking_notice_is_not_a_specialty():
    r = C.row("가상의사", "가상과", None, "실신, 오후 4시 이후 초진환자 예약 불가능입니다", "https://h.example")
    assert r["official_focus"] == ["실신"] and "초진환자" in r["restrictions"]


def rows(*names):
    return [C.row(n, "가상과", "교수", "실신", "https://h.example") for n in names]


def test_recheck_keeps_ids_and_never_deletes():
    docs = C.merge([], "h", rows("가상의사가", "가상의사나"), {"가상과"})
    ids = {d["name"]: d["id"] for d in docs}
    docs = C.merge(docs, "h", rows("가상의사나", "가상의사다"), {"가상과"})
    by = {d["name"]: d for d in docs}
    assert len(docs) == 3 and all(by[n]["id"] == i for n, i in ids.items())
    assert by["가상의사가"]["verification"]["status"] == "needs_check" and by["가상의사가"]["affiliation"]["status"] == "unknown"
    # 과 목록을 읽지 못한 날에는 아무도 사라진 것으로 보지 않는다
    before = json.dumps(docs, ensure_ascii=False)
    assert json.dumps(C.merge(docs, "h", [], set()), ensure_ascii=False) == before


def test_only_public_job_information_is_stored():
    allowed = {"id", "name", "hospital_id", "department", "papers", "affiliation", "first_visit", "position", "restrictions", "official_focus", "official_url", "uncertain", "verification"}
    assert all(set(d) <= allowed for d in REG["doctors"])
    assert not [d["id"] for d in REG["doctors"] for v in d["official_focus"] if "@" in v or "010-" in v]


def test_registry_ids_are_unique_and_unopened_hospitals_stay_candidates():
    ids = [d["id"] for d in REG["doctors"]]
    assert len(ids) == len(set(ids)) and len(REG["hospitals"]) == 17
    unopened = {h["id"] for h in REG["hospitals"] if h["verification"]["status"] != "verified"}
    assert all(d["verification"]["status"] == "needs_check" for d in REG["doctors"] if d["hospital_id"] in unopened)


def test_deep_vein_thrombosis_is_not_arrhythmia():
    assert not knowledge.term_hit("부정맥", "심부정맥혈전증") and not knowledge.term_hit("부정맥", "심부정맥 혈전증")
    assert knowledge.term_hit("부정맥", "심부정맥혈전증, 부정맥") and knowledge.term_hit("심부정맥혈전증", "심부정맥혈전증")


@pytest.mark.parametrize("name,key", [("심장내과", "순환기내과"), ("혈관ㆍ이식외과", "혈관외과"), ("심장혈관외과", "흉부외과"), ("신경외과(척추)", "신경외과"), ("내분비대사내과", "내분비내과"), ("소아심장내과", "소아심장내과")])
def test_department_names_differ_by_hospital(name, key):
    assert match.dept_key(name) == key


def test_results_cover_several_hospitals_and_say_how_many_more():
    m = match.match(REG, INDEX, "심방세동과 두근거림")
    assert len(m["recommended"]) == 10 and len({i["hospital"] for i in m["recommended"]}) == 10
    assert m["matched_total"]["recommended"] > 10 and "명 더 있습니다" in match.to_markdown(m)
    assert not {i["hospital"] for i in m["recommended"]} & {"서울대학교병원", "경희대학교병원"}


def test_child_specialist_is_marked_for_adult_question():
    h = {"id": "h", "name": "가상병원", "region": "서울", "aliases": [], "centers": [], "tests": []}
    v = {"status": "verified", "method": "official_page_opened", "checked_on": match.today(), "evidence_urls": ["https://h.example"]}
    d = {"id": "h-1", "name": "가상의사", "hospital_id": "h", "department": "정형외과", "official_focus": ["소아척추"], "verification": v}
    reg = {"hospitals": [h], "doctors": [d], "devices": []}
    assert any("소아" in x for x in match.match(reg, INDEX, "허리통증")["recommended"][0]["may_not_fit"])
    assert not any("소아" in x for x in match.match(reg, INDEX, "아이의 허리통증")["recommended"][0]["may_not_fit"])
