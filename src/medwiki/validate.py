"""13계층 검증. 실행하지 못한 검사는 통과가 아니라 UNVERIFIED로 보고한다."""
from __future__ import annotations
import re
from collections import defaultdict
from decimal import Decimal

from . import criteria, privacy, textsource, units
from .store import SCHEMA, Repo, event_date, normalized_value, shape_errors
from .util import (FAIL, HUMAN, PASS, STATUSES, UNVERIFIED, WARNING, Finding, MedwikiError, overall, parse_partial, read_json,
                   sha256, today)

LAYERS = {
    "01-structure": "데이터 구조", "02-source": "원본 출처", "03-original": "원문과 추출값 대조", "04-numeric": "숫자와 단위",
    "05-dates": "날짜와 시간 순서", "06-patient": "환자 구분", "07-logic": "논리적 모순", "08-relations": "약물·검사 관계",
    "09-criteria": "진단 기준 조건", "10-citations": "문헌 인용", "11-evidence": "근거 수준", "12-ai-facts": "AI 내용과 사실 분리",
    "13-privacy": "개인정보",
}
EVIDENCE_LEVELS = ("guideline", "consensus", "systematic_review", "rct", "cohort", "case_control", "cross_sectional", "case_report", "review", "expert_opinion", "unknown")
WEAK = ("case_report", "review", "expert_opinion", "unknown")
RESULT_TYPES = ("test_result", "imaging_report")
PAST_DATES = ("occurred", "onset", "ended", "performed", "collected", "reported", "visit")
DATE_KO = {"occurred": "발생일", "onset": "시작일", "ended": "종료일", "performed": "검사일", "collected": "채취일", "reported": "보고일", "visit": "진료일", "scheduled": "예정일"}


def _f(layer, status, msg, ref=""):
    return Finding(layer, status, msg, ref)


def structure(r: Repo):
    out = [_f("01-structure", FAIL, p, "records/ledger.jsonl") for p in r.problems]
    if not r.entries and not out:
        return [_f("01-structure", UNVERIFIED, "아직 기록이 없어 검증할 대상이 없음")]
    seen = set()
    for e in r.entries:
        ref = e["body"].get("id") or e["body"].get("event_id", "")
        out += [_f("01-structure", FAIL, m, ref) for m in shape_errors(e["kind"], e["body"])]
        if e["kind"] in ("event", "source"):
            if ref in seen:
                out.append(_f("01-structure", FAIL, "같은 식별자가 두 번 기록됨", ref))
            seen.add(ref)
        elif ref not in seen:
            out.append(_f("01-structure", FAIL, "없는 사건을 가리킴", ref))
    if r.entries and not out:
        out.append(_f("01-structure", PASS, f"원장 {len(r.entries)}줄의 구조와 해시 연결 확인"))
    if r.entries:
        ok, why = r.git_append_only()
        if ok is None:
            out.append(_f("01-structure", UNVERIFIED, f"추가 전용 여부를 Git과 대조하지 못함: {why}"))
        elif not ok:
            out.append(_f("01-structure", FAIL, "마지막 커밋에 있던 원장 줄이 바뀌거나 지워짐", "records/ledger.jsonl"))
        else:
            out.append(_f("01-structure", PASS, "마지막 커밋의 원장이 그대로 보존됨"))
    return out


def source(r: Repo):
    out, srcs = [], r.sources
    for ev in r.events():
        sid = ev["source"]["id"]
        s = srcs.get(sid)
        if not s:
            out.append(_f("02-source", FAIL, f"등록되지 않은 출처 {sid}", ev["id"]))
            continue
        if s["kind"] in ("document", "image") and not ev["source"].get("quote"):
            out.append(_f("02-source", WARNING, "원문 인용이 없어 값의 근거를 확인할 수 없음", ev["id"]))
        elif s["kind"] in ("conversation", "self_report") and not s.get("text"):
            out.append(_f("02-source", WARNING, "대화 원문이 출처에 없음", ev["id"]))
        else:
            out.append(_f("02-source", PASS, "출처 확인", ev["id"]))
        if s.get("pages") and ev["source"].get("page", 1) > s["pages"]:
            out.append(_f("02-source", FAIL, f"쪽 번호가 문서 쪽수({s['pages']})를 넘음", ev["id"]))
    return out


def _quote_checks(ev) -> list[Finding]:
    """원본 파일이 없어도 할 수 있는 검사: 인용문 안에 값과 단위가 그대로 있는가."""
    out, d, src = [], ev["data"], ev["source"]
    q = src.get("quote")
    if ev["type"] != "test_result" or "value" not in d or not q:
        return out
    if not textsource.number_in(d["value"], q):
        out.append(_f("03-original", FAIL, f"인용문에 값 {d['value']}이(가) 없음", ev["id"]))
    unit_text = q + " " + src.get("unit_quote", "")
    if d.get("unit") and not textsource.unit_in(d["unit"], unit_text):
        other = [u for u in units.catalog().get(d.get("test_key"), {}).get("units", {}) if u != units.ucum(d["unit"]) and textsource.unit_in(u, unit_text)]
        out.append(_f("03-original", FAIL if other else WARNING,
                      f"인용문의 단위가 {'기록한 단위와 다름: ' + other[0] if other else '확인되지 않음'} (기록: {d['unit']})", ev["id"]))
    if d.get("comparator") and not re.search(r"[<>≤≥]|미만|이하|이상|초과", q):
        out.append(_f("03-original", FAIL, "인용문에 부등호가 없는데 기록에는 있음", ev["id"]))
    if not d.get("comparator") and re.search(r"[<>≤≥]\s*" + re.escape(d["value"]) + r"(?![\d.])", q) and len(textsource.numbers(q)) == 1:
        out.append(_f("03-original", FAIL, "인용문의 부등호가 기록에서 빠짐", ev["id"]))
    return out


def original(r: Repo):
    out, cache, srcs, att = [], {}, r.sources, r.attested
    for ev in r.events():
        s = srcs.get(ev["source"]["id"])
        if not s:
            continue
        bad = _quote_checks(ev)
        out += bad
        if ev["id"] in att:
            a = att[ev["id"]]
            out.append(_f("03-original", PASS if a["result"] == "matches_original" else FAIL,
                          "사람이 원본과 대조함" if a["result"] == "matches_original" else "사람이 원본과 다르다고 확인함", ev["id"]))
            continue
        q = ev["source"].get("quote")
        if s["kind"] in ("conversation", "self_report"):
            if q and s.get("text"):
                ok = textsource.squash(q) in textsource.squash(s["text"])
                out.append(_f("03-original", PASS if ok else FAIL, "대화 원문과 일치" if ok else "대화 원문에 없는 인용", ev["id"]))
            else:
                out.append(_f("03-original", UNVERIFIED, "대조할 대화 원문이나 인용이 없음", ev["id"]))
            continue
        if s["id"] not in cache:
            cache[s["id"]] = _load(r, s)
        pages, why, reliable, status = cache[s["id"]]
        if pages is None:
            out.append(_f("03-original", status, why, ev["id"]))
            continue
        if not q:
            out.append(_f("03-original", UNVERIFIED, "인용문이 없어 대조할 수 없음", ev["id"]))
            continue
        page = ev["source"].get("page")
        text = pages[page - 1] if page and page <= len(pages) else "\f".join(pages)
        if textsource.squash(q) not in textsource.squash(text):
            out.append(_f("03-original", FAIL if reliable else HUMAN, "원문에서 인용문을 찾지 못함" + ("" if reliable else "(OCR이라 사람이 확인해야 함)"), ev["id"]))
            continue
        whole = "\f".join(pages)
        dates = [k for k in ("collected", "performed", "reported", "visit") if k in ev["dates"] and not textsource.date_in(ev["dates"][k], whole)]
        out += [_f("03-original", FAIL if reliable else HUMAN, f"원문에 {DATE_KO[k]} {ev['dates'][k]}이(가) 없음", ev["id"]) for k in dates]
        if not bad and not dates:
            out.append(_f("03-original", PASS if reliable else HUMAN, f"원문과 일치({why})" if reliable else "OCR 글자와는 일치하나 사람이 이미지로 확인해야 함", ev["id"]))
    return out


def _load(r: Repo, s: dict):
    f = r.original_file(s)
    if not f:
        return None, "원본 문서가 없어 대조하지 못함", False, UNVERIFIED
    if not s.get("sha256"):
        return None, "등록할 때의 원본 해시가 없어 같은 문서인지 알 수 없음", False, UNVERIFIED
    if sha256(f.read_bytes()) != s["sha256"]:
        return None, "원본 파일이 등록할 때와 다름(해시 불일치)", False, FAIL
    pages, why, reliable = textsource.pages_of(f)
    return pages, why, reliable, UNVERIFIED


def numeric(r: Repo):
    out, series = [], defaultdict(list)
    for ev in r.events("test_result"):
        d = ev["data"]
        if "value" not in d:
            continue
        key = d.get("test_key")
        if not key:
            out.append(_f("04-numeric", UNVERIFIED, f"검사 항목 표에 없는 항목이라 단위와 범위를 검사하지 못함: {d['name']}", ev["id"]))
            continue
        cat = units.catalog().get(key)
        if not cat:
            out.append(_f("04-numeric", FAIL, f"없는 검사 항목 키: {key}", ev["id"]))
            continue
        try:
            v = units.convert(key, d["value"], d.get("unit", ""))
        except (MedwikiError, ValueError) as e:
            out.append(_f("04-numeric", FAIL, str(e), ev["id"]))
            continue
        lo, hi = map(Decimal, cat["plausible"])
        n = len(out)
        if not lo <= v <= hi:
            out.append(_f("04-numeric", HUMAN, f"{d['name']} {d['value']} {d.get('unit', '')}: 입력 오류 탐지 범위({lo}~{hi} {cat['unit']})를 벗어남. 소수점·단위를 원본과 확인 필요", ev["id"]))
        ref = d.get("ref", {})
        if "low" in ref and "high" in ref and Decimal(ref["low"]) > Decimal(ref["high"]):
            out.append(_f("04-numeric", FAIL, "참고 범위의 하한이 상한보다 큼", ev["id"]))
        if ref.get("unit") and units.ucum(ref["unit"]) != units.ucum(d.get("unit", "")):
            out.append(_f("04-numeric", HUMAN, f"값의 단위({d.get('unit')})와 참고 범위의 단위({ref['unit']})가 다름", ev["id"]))
        elif d.get("flag") and ("low" in ref or "high" in ref) and not d.get("comparator"):
            val, fl = Decimal(d["value"]), d["flag"].upper()
            if (fl in ("H", "HIGH", "▲", "↑") and "high" in ref and val <= Decimal(ref["high"])) or (fl in ("L", "LOW", "▼", "↓") and "low" in ref and val >= Decimal(ref["low"])):
                out.append(_f("04-numeric", HUMAN, f"이상 표시({d['flag']})와 참고 범위가 맞지 않음. 소수점·단위 확인 필요", ev["id"]))
        for prev_v, prev_id in series[key][-1:]:
            if prev_v > 0 and v > 0 and any(abs(v / prev_v / k - 1) <= Decimal("0.35") for k in (Decimal(10), Decimal("0.1"))):
                out.append(_f("04-numeric", HUMAN, f"직전 결과({prev_id})의 약 10배 또는 1/10. 소수점·단위 확인 필요", ev["id"]))
        series[key].append((v, ev["id"]))
        if len(out) == n:
            out.append(_f("04-numeric", PASS, "단위와 범위 확인", ev["id"]))
    return out


def dates(r: Repo):
    out, limit = [], today()
    births = [e["data"]["birth_year"] for e in r.events("profile") if "birth_year" in e["data"]]
    for ev in r.events():
        d, bad, span = ev["dates"], False, {}
        for k, v in d.items():
            if k in ("unknown", "as_stated"):
                continue
            try:
                span[k] = parse_partial(v)
            except ValueError as e:
                out.append(_f("05-dates", FAIL, f"{DATE_KO[k]}: {e}", ev["id"]))
                bad = True
        if not span and not d.get("unknown") and not bad:
            out.append(_f("05-dates", WARNING, "날짜가 없음(모르면 unknown: true로 표시)", ev["id"]))
            continue
        for k in PAST_DATES:
            if k in span and span[k][0] > limit:
                out.append(_f("05-dates", FAIL, f"{DATE_KO[k]}이(가) 미래임: {d[k]}", ev["id"]))
                bad = True
        for a, b in (("onset", "ended"), ("onset", "occurred"), ("collected", "reported"), ("performed", "reported"), ("occurred", "reported")):
            if a in span and b in span and span[a][0] > span[b][1]:
                out.append(_f("05-dates", FAIL, f"{DATE_KO[a]}({d[a]})이(가) {DATE_KO[b]}({d[b]})보다 늦음", ev["id"]))
                bad = True
        if births and any(int(s[1][:4]) < births[-1] for s in span.values()) and ev["type"] != "family_history":
            out.append(_f("05-dates", FAIL, "출생 이전의 날짜", ev["id"]))
            bad = True
        if not bad:
            out.append(_f("05-dates", PASS, "날짜 확인" if span else "날짜 모름으로 표시됨", ev["id"]))
    return out


def patient(r: Repo):
    out = []
    for e in r.entries:
        pid = e["body"].get("patient_id")
        if e["kind"] in ("event", "source") and pid != r.patient_id:
            out.append(_f("06-patient", FAIL, "다른 환자의 자료임(가명 ID 불일치)", e["body"].get("id", "")))
    used = {ev["source"]["id"] for ev in r.events()}
    for s in r.sources.values():
        if s["id"] not in used:
            continue
        res = s["patient_check"]["result"]
        if res == "mismatched":
            out.append(_f("06-patient", FAIL, "문서의 환자가 본인과 다르다고 확인됨", s["id"]))
        elif res == "unchecked":
            out.append(_f("06-patient", UNVERIFIED if s["kind"] in ("document", "image") else WARNING, "문서의 환자가 본인인지 확인하지 않음", s["id"]))
        else:
            out.append(_f("06-patient", PASS, "본인 자료 확인", s["id"]))
    sexes = {e["data"]["sex"] for e in r.events("profile") if "sex" in e["data"]}
    years = {e["data"]["birth_year"] for e in r.events("profile") if "birth_year" in e["data"]}
    if len(sexes) > 1 or len(years) > 1:
        out.append(_f("06-patient", FAIL, "서로 다른 기본 정보가 함께 유효함. 다른 사람의 자료가 섞였을 수 있음"))
    return out


def _nkey(s: str) -> str:
    return re.sub(r"[\s\-_()]", "", s or "").lower()


def exclusive_ok(statuses) -> bool:
    """확진과 배제는 함께 유효할 수 없다. formal/MedWiki/Record.lean의 consistent와 같다."""
    return not {"confirmed", "ruled_out"} <= set(statuses)


def accepts_result(order_state: str) -> bool:
    """취소된 검사에는 결과를 붙일 수 없다. formal/MedWiki/Record.lean의 acceptsResult와 같다."""
    return order_state != "cancelled"


def logic(r: Repo):
    out, evs = [], r.events()
    all_ev, gone = r.all_events, r.superseded
    for ev in all_ev.values():
        for old in ev.get("supersedes", []):
            if old not in all_ev:
                out.append(_f("07-logic", FAIL, f"없는 사건을 정정함: {old}", ev["id"]))
            elif old == ev["id"]:
                out.append(_f("07-logic", FAIL, "자기 자신을 정정함", ev["id"]))
            elif gone.get(old) not in (ev["id"], None) and ev["id"] not in r.retracted:
                out.append(_f("07-logic", FAIL, f"이미 {gone[old]}(으)로 정정된 사건을 다시 정정함: {old}", ev["id"]))
        out += [_f("07-logic", FAIL, f"없는 사건을 가리킴: {x}", ev["id"]) for f in ("related", "conflicts_with") for x in ev.get(f, []) if x not in all_ev]
    cond, allergy, same = defaultdict(list), defaultdict(list), defaultdict(list)
    for ev in evs:
        if ev["type"] == "condition":
            cond[_nkey(ev["data"]["name"])].append(ev)
        elif ev["type"] == "allergy":
            allergy[_nkey(ev["data"]["substance"])].append(ev)
        elif ev["type"] == "test_result" and "value" in ev["data"] and event_date(ev):
            d = ev["data"]
            same[(d.get("test_key") or _nkey(d["name"]), event_date(ev), ev.get("institution", ""), d.get("posture", ""), d.get("specimen", ""))].append(ev)
    for name, xs in cond.items():
        st = {x["data"]["clinical_status"] for x in xs}
        if not exclusive_ok(st) or {"confirmed", "suspected"} <= st and len({event_date(x) for x in xs}) == 1:
            out.append(_f("07-logic", HUMAN, f"'{xs[0]['data']['name']}'에 서로 배타적인 상태({', '.join(sorted(st))})가 함께 유효함", xs[-1]["id"]))
        for x in xs:
            if x["data"]["clinical_status"] == "confirmed" and x["assertion"] in ("patient_experience", "unconfirmed"):
                out.append(_f("07-logic", FAIL, "본인 경험이나 미확인 정보만으로 확진으로 기록함", x["id"]))
            elif x["data"]["clinical_status"] == "confirmed" and x["assertion"] == "patient_recall_of_clinician":
                out.append(_f("07-logic", WARNING, "확진 근거가 본인 기억뿐임. 의무기록으로 확인 필요", x["id"]))
    for xs in allergy.values():
        if {"present", "absent"} <= {x["data"]["status"] for x in xs}:
            out.append(_f("07-logic", HUMAN, f"'{xs[0]['data']['substance']}' 알레르기가 있음과 없음으로 함께 기록됨", xs[-1]["id"]))
    for (_, day, *_), xs in same.items():
        vals = {(normalized_value(x) or (x["data"]["value"], x["data"].get("unit")))[0] for x in xs}
        if len(day) == 10 and len(vals) > 1:
            out.append(_f("07-logic", HUMAN, f"같은 날 같은 기관의 {xs[0]['data']['name']} 값이 서로 다름({' / '.join(sorted(vals))})", xs[-1]["id"]))
    topics = defaultdict(list)
    for ev in evs:
        if ev["type"] == "clinician_statement" and ev["data"].get("topic") and ev["data"].get("stance"):
            topics[_nkey(ev["data"]["topic"])].append(ev)
    for xs in topics.values():
        if {"supports", "opposes"} <= {x["data"]["stance"] for x in xs}:
            out.append(_f("07-logic", HUMAN, f"'{xs[0]['data']['topic']}'에 대한 의료진 소견이 엇갈림. 한쪽을 고르지 말고 함께 보여 줄 것", xs[-1]["id"]))
    if evs and not any(f.status in (FAIL, HUMAN) for f in out):
        out.append(_f("07-logic", PASS, f"유효 사건 {len(evs)}건에서 모순을 찾지 못함"))
    return out


def order_status(r: Repo) -> dict:
    """검사 일정 ID -> 마지막 상태. 취소는 되돌릴 수 없고, 다시 하려면 새 일정이 필요하다."""
    st = {}
    for ev in r.events("test_order"):
        st[ev["id"]] = ev["data"]["status"]
    for ev in r.all_events.values():  # 취소가 정정으로 기록된 경우 이전 ID도 취소로 본다
        if ev["type"] == "test_order" and ev["id"] not in r.retracted:
            for old in ev.get("supersedes", []):
                st[old] = ev["data"]["status"]
    for ev in r.events("test_order"):
        if ev["data"].get("order_id"):
            st[ev["data"]["order_id"]] = ev["data"]["status"]
    return st


def med_status(r: Repo, types=("medication", "supplement")) -> dict:
    """약마다 시작·중단·재개를 시간순으로 따라가 현재 상태를 정한다."""
    out: dict = {}
    for ev in r.events(*types):
        k = (ev["type"], _nkey(ev["data"].get("ingredient") or ev["data"]["name"]))
        out.setdefault(k, []).append(ev)
    return {k: {"name": v[-1]["data"]["name"], "type": k[0], "active": v[-1]["data"]["action"] != "stop", "last": v[-1], "log": v} for k, v in out.items()}


def relations(r: Repo):
    out, orders, evs = [], order_status(r), r.all_events
    for ev in r.events(*RESULT_TYPES):
        oid = ev["data"].get("order_id")
        if not oid:
            continue
        if oid not in evs or evs[oid]["type"] != "test_order":
            out.append(_f("08-relations", FAIL, "연결된 검사 일정이 없음", ev["id"]))
        elif not accepts_result(orders.get(oid, "planned")):
            out.append(_f("08-relations", FAIL, "취소된 검사에 결과가 연결됨", ev["id"]))
        else:
            out.append(_f("08-relations", PASS, "검사 일정과 결과 연결 확인", ev["id"]))
    for oid, st in orders.items():
        if st == "planned" and oid in evs:
            d = evs[oid]["dates"].get("scheduled")
            if d and d[:10] < today()[:len(d[:10])] and oid not in {e["data"].get("order_id") for e in r.events(*RESULT_TYPES)}:
                out.append(_f("08-relations", WARNING, f"예정일({d})이 지났는데 시행·취소 여부를 모름", oid))
    absent = {_nkey(e["data"]["substance"]): e for e in r.events("allergy") if e["data"]["status"] in ("present", "suspected")}
    for k, m in med_status(r).items():
        log = m["log"]
        for a, b in zip(log, log[1:]):
            x, y = a["data"]["action"], b["data"]["action"]
            if y == "resume" and x != "stop":
                out.append(_f("08-relations", WARNING, f"{m['name']}: 중단 기록 없이 재개됨", b["id"]))
            if x == "stop" and y in ("stop", "change"):
                out.append(_f("08-relations", WARNING, f"{m['name']}: 이미 중단된 약에 '{y}' 기록", b["id"]))
        if log[0]["data"]["action"] == "resume":
            out.append(_f("08-relations", WARNING, f"{m['name']}: 이전 복용 기록 없이 재개됨", log[0]["id"]))
        names = {_nkey(log[-1]["data"]["name"]), _nkey(log[-1]["data"].get("ingredient", ""))} - {""}
        hit = [s for s in absent if any(s and (s in n or n in s) for n in names)]
        if m["active"] and hit:
            out.append(_f("08-relations", HUMAN, f"알레르기로 기록된 성분과 이름이 겹치는 약을 복용 중: {m['name']}. 의료진·약사에게 확인", log[-1]["id"]))
        out.append(_f("08-relations", PASS, f"{m['name']}: 복용 이력 확인", log[-1]["id"]))
    return out


def analyses(r: Repo) -> list[tuple[str, dict]]:
    return [(str(p.relative_to(r.root)), read_json(p)) for p in sorted((r.root / "analysis-history").glob("*.json"))]


def hypotheses(r: Repo) -> list[dict]:
    return read_json(r.root / "analysis/hypotheses.json", {"hypotheses": []})["hypotheses"]


def criteria_layer(r: Repo):
    """저장된 기준 판정을 당시 사용한 사건으로 다시 계산해 같은지 본다."""
    out, evs = [], r.all_events
    for path, a in analyses(r):
        for c in a.get("criteria", []):
            lib = criteria.library().get(c["criterion"])
            if not lib or lib["version"] != c.get("version"):
                out.append(_f("09-criteria", UNVERIFIED, f"{c['criterion']}: 당시 기준 판이 없어 다시 계산할 수 없음. 새 판으로 재평가 필요", path))
                continue
            ids = {i for x in c["atoms"] for i in x.get("events", [])}
            lost = [i for i in ids if i not in evs]
            if lost:
                out.append(_f("09-criteria", FAIL, f"{lib['name']}: 없는 기록으로 판정함({lost[0]})", path))
                continue
            used = [evs[i] for i in ids]
            facts = {x["id"]: x["value"] == "T" for x in c["atoms"] if not x.get("events") and x["value"] != "U"}
            assign, _, _ = criteria.assign_from_events(lib["expr"], used, {k: v for k, v in facts.items() if k in {n.get("fact") for n in criteria.atoms(lib["expr"])}})
            again = criteria.evaluate(lib["expr"], assign)
            out.append(_f("09-criteria", PASS if again == c["result"] else FAIL, f"{lib['name']}: 저장 {c['result']}, 재계산 {again}", path))
            stale = [i for i in ids if r.state(i) != "active"]
            if stale:
                out.append(_f("09-criteria", HUMAN, f"{lib['name']}: 판정에 쓴 기록이 나중에 정정됨. 재평가 필요", path))
    return out


def _evidence(r: Repo):
    for h in hypotheses(r):
        if h["status"] != "closed":
            for side in ("supporting", "opposing"):
                for e in h.get(side, []):
                    yield f"analysis/hypotheses.json:{h['id']}", e
    for path, a in analyses(r):
        for e in a.get("evidence", []):
            yield path, e


def _cached_claims(r: Repo) -> dict:
    from .knowledge import cached_docs
    out = {}
    for d in cached_docs(r):
        for c in d.get("claims", []):
            if c.get("pmid"):
                out[(d["id"], c["id"])] = c
    return out


def citations(r: Repo):
    out, claims = [], _cached_claims(r)
    refs = read_json(r.root / "knowledge-references.json", {"retracted_pmids": []})
    retracted = set(refs.get("retracted_pmids", []))
    for ref, e in _evidence(r):
        if e.get("pmid") and str(e["pmid"]) in retracted:
            out.append(_f("10-citations", FAIL, f"철회된 논문을 근거로 씀: PMID {e['pmid']}", ref))
        elif e.get("claim"):
            doc, _, cid = e["claim"].partition("#")
            c = claims.get((doc, cid))
            if not c:
                out.append(_f("10-citations", UNVERIFIED, f"캐시에 없는 지식 주장: {e['claim']}", ref))
            elif c.get("status") != "verified":
                out.append(_f("10-citations", UNVERIFIED, f"원문 문장으로 확인되지 않은 주장: {e['claim']}", ref))
            else:
                out.append(_f("10-citations", PASS, f"인용 확인 {e['claim']} (PMID {c['pmid']})", ref))
        elif e.get("pmid"):
            out.append(_f("10-citations", UNVERIFIED, f"초록 문장으로 확인되지 않은 인용: PMID {e['pmid']}", ref))
        elif e.get("event"):
            st = r.state(e["event"]) if e["event"] in r.all_events else None
            out.append(_f("10-citations", FAIL if st is None else PASS if st == "active" else HUMAN,
                          "없는 사건을 근거로 씀" if st is None else "환자 기록 근거 확인" if st == "active" else "정정되거나 철회된 기록을 근거로 씀. 재검토 필요", ref))
        else:
            out.append(_f("10-citations", FAIL, f"출처 없는 근거: {e.get('text', '')[:40]}", ref))
    return out


def evidence_level(r: Repo):
    out, claims = [], _cached_claims(r)
    for h in hypotheses(r):
        if h["status"] == "closed":
            continue
        lit = []
        for side in ("supporting", "opposing"):
            for e in h.get(side, []):
                if e.get("event"):
                    continue
                doc, _, cid = (e.get("claim") or "").partition("#")
                lv = e.get("level") or claims.get((doc, cid), {}).get("level")
                ref = f"analysis/hypotheses.json:{h['id']}"
                if lv not in EVIDENCE_LEVELS:
                    out.append(_f("11-evidence", UNVERIFIED, "근거 수준이 표시되지 않음", ref))
                else:
                    lit.append(lv)
        if lit:
            weak = all(x in WEAK for x in lit)
            out.append(_f("11-evidence", WARNING if weak else PASS, "문헌 근거가 모두 낮은 수준(증례·일반 종설·미상)" if weak else "근거 수준 표시 확인", h["id"]))
    return out


AI_PHRASE = re.compile(r"(?:가능성이\s*(?:높|있|크)|의심(?:됨|된다|해\s*볼)|추정(?:됨|된다|할\s*수)|으?로\s*보인다|으?로\s*생각된다|시사(?:함|한다)|때문인\s*것으로|likely|suggests?|consistent with)", re.I)
PERCENT_GUESS = re.compile(r"(?:확률|가능성|신뢰도|probability|likelihood)[^.\n]{0,15}\d{1,3}(?:\.\d+)?\s*(?:%|퍼센트)|\d{1,3}(?:\.\d+)?\s*(?:%|퍼센트)[^.\n]{0,8}(?:확률|가능성)", re.I)


def ai_facts(r: Repo):
    out, srcs = [], r.sources
    for ev in r.events():
        s = srcs.get(ev["source"]["id"], {})
        q = textsource.squash(ev["source"].get("quote", "") + s.get("text", ""))
        for field, text in [("title", ev["title"]), ("note", ev.get("note", ""))] + [(k, v) for k, v in ev["data"].items() if isinstance(v, str)]:
            m = AI_PHRASE.search(text)
            if m and textsource.squash(m.group()) not in q:
                out.append(_f("12-ai-facts", HUMAN, f"원문에 없는 해석 표현이 사실 기록에 있음({field}: '{m.group()}'). 해석이면 analysis로 옮길 것", ev["id"]))
                break
    for h in hypotheses(r):
        ref = f"analysis/hypotheses.json:{h['id']}"
        if h.get("author_type") != "ai" and h.get("author_type") != "human":
            out.append(_f("12-ai-facts", FAIL, "가설 작성 주체가 표시되지 않음", ref))
        if PERCENT_GUESS.search(str({k: v for k, v in h.items() if k != "history"})):
            out.append(_f("12-ai-facts", FAIL, "검증된 예측모델 없이 확률·퍼센트를 적음", ref))
        if h["status"] != "closed" and not h.get("opposing") and not h.get("opposing_search"):
            out.append(_f("12-ai-facts", FAIL, "반대 근거를 찾은 기록이 없음", ref))
    if (r.events() or hypotheses(r)) and not out:
        out.append(_f("12-ai-facts", PASS, "사실 기록과 해석이 분리되어 있음"))
    return out


def privacy_layer(r: Repo):
    out = []
    for e in r.entries:
        import json
        for _, kind in privacy.scan_text(json.dumps(e["body"], ensure_ascii=False)):
            out.append(_f("13-privacy", FAIL, f"원장에 {kind} 의심. 원장에 추가하기 전에 가려야 함", e["body"].get("id", "")))
    import subprocess
    try:
        g = subprocess.run(["git", "-C", str(r.root), "ls-files", "originals", ".private"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        g = None
    if g is None or g.returncode:
        out.append(_f("13-privacy", UNVERIFIED, "Git 저장소가 아니어서 원본의 커밋 여부를 확인하지 못함"))
    else:
        out += [_f("13-privacy", FAIL, "원본 의료 문서가 Git에 올라가 있음", f) for f in g.stdout.splitlines() if not f.endswith(("README.md", ".gitkeep"))]
    if r.entries and not (r.config.get("consent") or {}).get("confirmed"):
        out.append(_f("13-privacy", WARNING, "당사자 동의를 확인한 기록이 없음. 동의를 받은 뒤 patient.json의 consent를 채울 것", "patient.json"))
    if not out:
        out.append(_f("13-privacy", PASS, "원장과 Git 추적 파일에서 식별정보를 찾지 못함"))
    return out


CHECKS = {"01-structure": structure, "02-source": source, "03-original": original, "04-numeric": numeric, "05-dates": dates, "06-patient": patient,
          "07-logic": logic, "08-relations": relations, "09-criteria": criteria_layer, "10-citations": citations, "11-evidence": evidence_level,
          "12-ai-facts": ai_facts, "13-privacy": privacy_layer}


def run(r: Repo, only=None) -> dict:
    """계층별 결과. 대상이 없는 계층은 통과로 세지 않고 '해당 없음'(applicable=False)으로 둔다."""
    layers, findings = [], []
    shape_bad = any(shape_errors(e["kind"], e["body"]) for e in r.entries)
    for key, fn in CHECKS.items():
        if only and key not in only:
            continue
        if shape_bad and key != "01-structure":
            fs = [_f(key, UNVERIFIED, "데이터 구조 오류를 먼저 고쳐야 검사할 수 있음")]
        else:
            fs = fn(r)
        findings += fs
        counts = {s: sum(f.status == s for f in fs) for s in STATUSES}
        layers.append({"layer": key, "name": LAYERS[key], "applicable": bool(fs), "status": overall(fs) if fs else None, "counts": counts})
    return {"patient_id": r.patient_id, "ledger_head": r.head, "overall": overall(findings), "layers": layers, "findings": [f.to_dict() for f in findings]}
