"""단계적 조회. 질문의 뜻을 나누고 필요한 기록과 지식만 꺼낸다. 답을 만들지는 않는다(답은 Agent가 근거를 달아 쓴다)."""
from __future__ import annotations
import re
from datetime import date, timedelta

from . import compare, knowledge, privacy, triage, units
from .store import ASSERTION_KO, TYPE_KO, Repo, event_date, sort_key
from .util import parse_partial, read_json, today
from .validate import hypotheses, med_status, order_status

INTENTS = [
    ("add_record", r"추가할|추가해|올릴게|입력해|기록해|넣어\s*줘|업로드", ["medical-document-intake", "medical-data-extraction"]),
    ("handoff", r"다른\s*(?:AI|에이아이|모델)|이어서\s*(?:분석|작업)|넘겨|인수인계", ["cross-model-handoff"]),
    ("visit_prep", r"진료.{0,12}(?:예정|준비|자료)|교수님께|의사.{0,6}보여|A4|한\s*장", ["visit-preparation", "medical-report-generation"]),
    ("doctor_match", r"진료과|어느\s*과|무슨\s*과|의료진|교수.{0,8}(?:추천|누구)|병원.{0,10}(?:추천|어디|적합)|명의", ["doctor-matching-korea", "hospital-research-korea"]),
    ("reassess", r"새로운\s*(?:의학\s*)?(?:연구|논문|검사)|다시\s*검토|재평가|기존\s*분석", ["retrospective-reassessment", "knowledge-synchronization"]),
    ("comparability", r"결과가\s*(?:달라|다르)|장비.{0,10}차이|조건.{0,8}차이|다른\s*병원에서.{0,12}(?:같은|동일)", ["laboratory-analysis", "medical-device-research"]),
    ("compare", r"비교|변화|달라진|추이|추세|예전보다", ["laboratory-analysis", "medical-timeline"]),
    ("open_problems", r"확인되지\s*않은|미해결|추가로\s*확인|놓친|빠진|누락", ["missing-information-detection", "contradiction-detection"]),
    ("medication", r"복용|약\s|약을|약물|영양제|처방", ["medication-management", "supplement-management"]),
    ("symptom", r"증상|아프|아파|통증|어지|두근|저리|피곤|불면|숨", ["symptom-tracking", "medical-timeline"]),
    ("literature", r"논문|가이드라인|지침|최신\s*연구", ["medical-literature-research", "evidence-evaluation"]),
    ("explain", r"뭐야|무엇|의미|무슨\s*뜻|왜|원인", ["medical-knowledge-retrieval", "clinical-reasoning"]),
]
WORD = re.compile(r"[가-힣A-Za-z0-9.+-]{2,}")
STOP = {"지금까지", "있는", "없는", "내용", "정리", "정리해", "찾아서", "알려줘", "해줘", "해서", "그리고", "관련", "최근", "동안", "발생한", "과거", "결과", "검사", "병원", "기록", "이전", "부분을", "변화된", "내가", "나의", "내일", "예정이야", "만들어"}


def event_text(ev: dict) -> str:
    vals = []
    for v in ev["data"].values():
        vals += [v] if isinstance(v, str) else [str(x) for x in v] if isinstance(v, list) else []
    key = ev["data"].get("test_key")
    if key in units.catalog():
        t = units.catalog()[key]
        vals += [t["ko"], t["en"], t.get("abbr", ""), *t["synonyms"]]
    return " ".join([ev["title"], ev.get("note", ""), ev.get("institution", ""), *vals])


def matches(word: str, text: str) -> bool:
    return knowledge.term_hit(word, text)


def period(q: str) -> tuple[str, str] | None:
    """'최근 한 달', '지난 6개월', '2025년', '2025년 3월'을 날짜 범위로 바꾼다."""
    ko = {"한": 1, "두": 2, "세": 3, "네": 4, "반": 6}
    t = date.fromisoformat(today())
    m = re.search(r"(?:최근|지난)\s*(\d+|한|두|세|네)\s*(년|개월|달|주|일)", q)
    if m:
        n = ko.get(m[1]) or int(m[1])
        days = {"년": 366, "개월": 31, "달": 31, "주": 7, "일": 1}[m[2]] * n
        return (t - timedelta(days=days)).isoformat(), t.isoformat()
    m = re.search(r"(20\d{2})년(?:\s*(\d{1,2})월)?", q)
    if m:
        return parse_partial(m[1] + (f"-{int(m[2]):02d}" if m[2] else ""))
    if "작년" in q:
        return parse_partial(str(t.year - 1))
    return parse_partial(str(t.year)) if "올해" in q else None


def brief(ev: dict) -> dict:
    d = ev["data"]
    core = d.get("value_text") or " ".join(x for x in ((d.get("comparator") or "") + d["value"] if "value" in d else "", d.get("unit", "")) if x)
    core = core or d.get("statement") or d.get("question") or d.get("impression") or d.get("clinical_status") or d.get("action") or d.get("status") or ""
    return {"id": ev["id"], "date": event_date(ev) or "날짜 모름", "type": TYPE_KO[ev["type"]], "title": ev["title"], "value": core, "basis": ASSERTION_KO[ev["assertion"]], "institution": ev.get("institution", "")}


def ask(r: Repo, q: str, budget: int = 30) -> dict:
    steps, intents, skills = [], [], []
    for name, rx, sk in INTENTS:
        if re.search(rx, q, re.I):
            intents.append(name)
            skills += [s for s in sk if s not in skills]
    intents = intents or ["explain"]
    skills = skills or ["medical-knowledge-retrieval"]
    steps.append(f"질문 의도: {', '.join(intents)}")
    alarm = triage.check(q)
    span = period(q)
    keys = {t["key"] for t in units.catalog().values() for n in [t["ko"], t["en"], t["abbr"], *t["synonyms"]] if n and matches(n, q)}
    words = [re.sub(r"(?:에서|으로|에게|부터|까지|처럼|이랑|하고|은|는|이|가|을|를|의|에|와|과|도|로)$", "", w) for w in WORD.findall(q)]
    words = [w for w in dict.fromkeys(words) if len(w) >= 2 and w not in STOP]
    evs = r.events()
    docs = knowledge.cached_docs(r)
    index = {"docs": [{**d, "review_status": d["review"]["status"], "last_checked": d["review"]["last_checked"], "markdown": f"knowledge-cache/{d['id']}.md"} for d in docs]}

    def inside(e):
        if not span:
            return True
        d = event_date(e)
        if not d:
            return False
        a, b = parse_partial(d)
        return a <= span[1] and b >= span[0]

    picked: dict = {}
    def take(e, why):
        picked.setdefault(e["id"], {**brief(e), "why": []})["why"].append(why)

    direct = [e for e in evs if inside(e) and (e["data"].get("test_key") in keys or any(matches(w, event_text(e)) for w in words))]
    for e in direct:
        take(e, "질문의 말과 일치")
    steps.append(f"직접 일치한 기록 {len(direct)}건" + (f" (기간 {span[0]}~{span[1]})" if span else ""))
    if "symptom" in intents:
        sym = [e for e in evs if e["type"] in ("symptom", "symptom_episode") and inside(e)]
        for e in sym:
            take(e, "기간 안의 증상")
        steps.append(f"증상 기록 {len(sym)}건")
        # 증상 → 공용 지식 → 관련 검사(기간 제한 없이 과거까지)
        text = " ".join(event_text(e) for e in sym)
        linked = {k for d in knowledge.search(index, text) for x in docs if x["id"] == d["id"] for k in x.get("test_keys", [])}
        old = [e for e in evs if e["type"] == "test_result" and e["data"].get("test_key") in linked]
        for e in old:
            take(e, "증상과 관련된 지식 문서가 언급하는 검사")
        steps.append(f"지식 문서를 거쳐 연결된 과거 검사 {len(old)}건")
    if {"compare", "add_record", "comparability"} & set(intents):
        res = compare.results(r)
        for e in ([x for x in res if x["data"].get("test_key") in keys] if keys else sorted(res, key=sort_key)[-20:]):
            take(e, "비교 대상 검사")
    if {"open_problems", "visit_prep", "doctor_match", "handoff"} & set(intents):
        for e in evs:
            if e["type"] in ("open_issue", "condition", "allergy", "symptom", "clinician_statement") or (e["type"] == "test_result" and compare.in_ref(e) in ("범위 위", "범위 아래")):
                take(e, "현재 문제와 배경")
        for m in med_status(r).values():
            if m["active"]:
                take(m["last"], "복용 중")
    if "medication" in intents:
        for e in r.events("medication", "supplement", "adverse_reaction", "allergy"):
            take(e, "약·부작용·알레르기")
    items = sorted(picked.values(), key=lambda x: (x["date"] == "날짜 모름", x["date"]), reverse=True)
    dropped, items = max(0, len(items) - budget), items[:budget]
    text = q + " " + " ".join(event_text(r.all_events[i["id"]]) for i in items)
    know = knowledge.search(index, text, keys | {r.all_events[i["id"]]["data"].get("test_key") for i in items} - {None}, limit=6)
    steps.append(f"공용 지식 문서 {len(know)}건(캐시 {len(docs)}건 중)")
    lock = read_json(r.root / "knowledge.lock.json", {})
    query, removed = privacy.safe_query(" ".join(words[:5]) or q, [r.patient_id])
    need = []
    if not docs:
        need.append("공용 지식 캐시가 없음: knowledge sync 실행")
    elif not lock.get("last_attempt", {}).get("ok"):
        need.append("마지막 동기화 실패: 지식이 최신인지 확인되지 않음")
    if not items:
        need.append("관련 기록을 찾지 못함. '없다'가 아니라 '기록되지 않았거나 다른 말로 적혔을 수 있음'으로 답할 것")
    return {"question": q, "triage": alarm, "intents": intents, "skills": skills, "steps": steps, "records": items, "records_omitted": dropped, "knowledge": know,
            "conflicts": [b for b in _conflicts(r)], "hypotheses": [{"id": h["id"], "title": h["title"], "status": h["status"]} for h in hypotheses(r) if h["status"] != "closed"],
            "pending_tests": [brief(r.all_events[i]) for i, s in order_status(r).items() if s == "planned" and i in r.all_events and r.state(i) == "active"],
            "needs": need, "external_query": {"text": query, "removed": removed, "rule": "외부 검색에는 이 문구만 쓰고, 기록의 내용이나 증상 조합을 덧붙이지 말 것"},
            "devices": devices(r, [x for i in items if (x := r.all_events[i["id"]])["type"] in ("test_result", "imaging_report")]) if "comparability" in intents else [],
            "knowledge_commit": lock.get("commit"), "ledger_head": r.head}


def devices(r: Repo, evs: list[dict], registry: dict | None = None) -> list[dict]:
    """검사에 쓰인 장비마다 공용 장비 정보를 붙인다. 적혀 있지 않으면 '장비 미상'으로 남긴다."""
    reg = registry if registry is not None else read_json(r.root / "knowledge-cache/_registry.json", {"devices": []})
    out: dict = {}
    for e in evs:
        d = e["data"].get("device") or {"status": "unknown"}
        name = " ".join(d[k] for k in ("manufacturer", "name", "model") if d.get(k)) if d["status"] != "unknown" else ""
        x = out.setdefault((d["status"], name), {"device": name or "장비 미상", "status": {"confirmed": "확인됨", "uncertain": "불확실", "unknown": "미확인"}[d["status"]], "events": [],
                                                  "public_info": knowledge.find_device(reg, d) if name else []})
        x["events"].append(e["id"])
    return list(out.values())


def _conflicts(r: Repo):
    from .validate import logic
    return [{"message": f.message, "ref": f.ref} for f in logic(r) if f.status in ("FAIL", "HUMAN_REVIEW_REQUIRED")]


def missing(r: Repo) -> dict:
    """정리하거나 확인할 거리. 새 검사를 권하는 것이 아니라 기록에서 비어 있거나 끝나지 않은 것을 모은다."""
    have = {e["type"] for e in r.events()}
    basics = {"profile": "출생연도·성별", "allergy": "알레르기(없으면 '없음'도 기록)", "family_history": "가족력", "medication": "복용 약", "condition": "과거 질환"}
    abnormal = {}
    for e in compare.results(r):
        k = e["data"].get("test_key") or e["data"]["name"]
        abnormal[k] = e  # 마지막 결과만 남긴다
    evs = r.all_events
    return {
        "basic_info_missing": [v for k, v in basics.items() if k not in have],
        "open_issues": [brief(e) for e in r.events("open_issue") if e["data"]["status"] == "open"],
        "last_result_out_of_range": [brief(e) | {"in_ref": compare.in_ref(e)} for e in abnormal.values() if compare.in_ref(e) in ("범위 위", "범위 아래")],
        "tests_not_done": [brief(evs[i]) | {"state": {"planned": "예정", "cancelled": "취소됨"}[s]} for i, s in order_status(r).items() if s != "completed" and i in evs and r.state(i) == "active"],
        "suspected_not_settled": [brief(e) for e in r.events("condition") if e["data"]["clinical_status"] == "suspected"],
        "conflicts": _conflicts(r),
        "device_unknown": [brief(e) for e in r.events("test_result", "imaging_report") if (e["data"].get("device") or {}).get("status") in ("uncertain",)],
        "undated": [brief(e) for e in r.events() if not event_date(e) and e["type"] not in ("profile", "allergy", "family_history")],
        "note": "기록에서 비었거나 끝나지 않은 것의 목록이며, 검사를 받으라는 뜻이 아닙니다. 필요한지는 의료진과 정하세요.",
    }
