"""진료과·병원·의료진 찾기.

점수나 순위표를 만들지 않는다. 우선순위(임상적 질문 → 공식 진료 분야 → 세부 전문 → 클리닉·검사 → 초진 → 연구 → 지역)를
사전식으로 비교하고, 병원 공식 페이지를 직접 연 기록이 없으면 추천이 아니라 '확인 필요 후보'로만 보여 준다.
"""
from __future__ import annotations
import re
from datetime import date

from . import knowledge
from .util import today

RECHECK_DAYS = 180
CHILD = re.compile(r"소아|신생아|아이|어린이|태아")
TRAINEE = ("임상강사", "전임의", "연수의")


def dept_key(name: str) -> str:
    """병원마다 다른 과 이름을 한 가지로 맞춘다. 비교할 때만 쓰고 원래 이름은 바꾸지 않는다."""
    n = re.sub(r"\(.*?\)|[\s·ㆍ]", "", name or "")
    if "소아" in n:
        return n
    if "혈관" in n and "외과" in n and "심장" not in n:
        return "혈관외과"
    if "흉부외과" in n or n == "심장혈관외과":
        return "흉부외과"
    for part, key in (("심장내과", "순환기내과"), ("순환기내과", "순환기내과"), ("내분비", "내분비내과"), ("신경외과", "신경외과")):
        if part in n:
            return key
    return n


def _fresh(v: dict) -> bool:
    d = v.get("checked_on")
    return bool(d) and (date.fromisoformat(today()) - date.fromisoformat(d)).days <= RECHECK_DAYS


def verified(v: dict) -> bool:
    return v.get("status") == "verified" and v.get("method") == "official_page_opened" and bool(v.get("evidence_urls")) and _fresh(v)


def departments(index: dict, text: str, keys=()) -> list[dict]:
    """질문과 겹치는 지식 문서가 가리키는 진료과. 왜 그 과인지 문서로 설명한다."""
    out: dict = {}
    docs = {d["id"]: d for d in index["docs"]}
    for hit in knowledge.search(index, text, keys, limit=10):
        for n, s in enumerate(docs[hit["id"]].get("specialties", [])):
            d = out.setdefault(s["dept"], {"dept": s["dept"], "focus": [], "because": [], "_w": 0})
            d["_w"] += hit["score"] * (2 if n == 0 else 1)
            if s.get("focus") and s["focus"] not in d["focus"]:
                d["focus"].append(s["focus"])
            d["because"].append({"doc": hit["id"], "title": hit["title"], "matched": hit["why"]})
    ranked = sorted(out.values(), key=lambda d: (-d["_w"], d["dept"]))
    for d in ranked:
        d.pop("_w")
    return ranked


def match(registry: dict, index: dict, question: str, hospitals=(), region=None, keys=(), limit=10) -> dict:
    hos = {h["id"]: h for h in registry["hospitals"]}
    want, unknown_h = set(), []
    for name in hospitals:
        exact = [h["id"] for h in hos.values() if name in (h["id"], h["name"], *h.get("aliases", []))]
        hit = exact or [h["id"] for h in hos.values() if knowledge.norm(name).replace(" ", "") in knowledge.norm(h["name"]).replace(" ", "")]
        want |= set(hit)
        if not hit:
            unknown_h.append(name)
    depts = departments(index, question, keys)
    order = {dept_key(d["dept"]): n for n, d in reversed(list(enumerate(depts[:4])))}
    focus = {f for d in depts[:4] for f in d["focus"]}
    topic_terms = {t for d in depts[:4] for b in d["because"] for t in b["matched"]} | focus
    by_id = {d["id"]: d for d in index["docs"]}
    paper_terms = topic_terms | {t for d in depts[:4] for b in d["because"] for t in [by_id[b["doc"]].get("title_en", ""), *by_id[b["doc"]]["terms"]] if t}
    names: dict = {}
    for d in registry["doctors"]:
        names.setdefault(d["name"], []).append(d)
    rec, check, excluded = [], [], []
    for d in registry["doctors"]:
        h = hos.get(d["hospital_id"])
        if not h or (want and h["id"] not in want) or (region and region not in h.get("region", "") and not want):
            continue
        official = " ".join(d.get("official_focus", []))
        asked = [t for t in d.get("official_focus", []) if knowledge.term_hit(t, question)]
        hits = sorted({knowledge.norm(t).replace(" ", ""): t for t in sorted({t for t in topic_terms if knowledge.term_hit(t, official)} | set(asked), reverse=True)}.values())
        child_only = bool(hits) and not CHILD.search(question) and (bool(CHILD.search(d.get("department") or "")) or all(CHILD.search(f) for f in d.get("official_focus", []) if any(knowledge.term_hit(t, f) for t in hits)))
        place = order.get(dept_key(d.get("department")), len(order))
        dept_ok = place < len(order)
        if not hits:
            papers = [p for p in d.get("papers", []) if any(knowledge.term_hit(t, p.get("title", "")) for t in paper_terms)]
            if papers:
                excluded.append({"doctor": d["name"], "hospital": h["name"], "why": "관련 논문은 있으나 공식 진료 분야에서 확인되지 않음", "papers": [p.get("pmid") for p in papers]})
            continue
        if d.get("affiliation", {}).get("status") == "moved":
            excluded.append({"doctor": d["name"], "hospital": h["name"], "why": f"소속이 바뀐 것으로 기록됨: {d['affiliation'].get('note', '')}"})
            continue
        v, ok = d.get("verification", {}), verified(d.get("verification", {}))
        clinic = [c["name"] for c in h.get("centers", []) if c.get("status") == "verified" and any(knowledge.term_hit(t, c["name"] + " " + " ".join(c.get("focus", []))) for t in topic_terms)]
        tests = [t["name"] for t in h.get("tests", []) if t.get("status") == "verified" and any(knowledge.term_hit(x, t["name"]) for x in topic_terms)]
        fv = d.get("first_visit", {}).get("status", "unknown")
        same = [x for x in names[d["name"]] if x["id"] != d["id"]]
        item = {
            "doctor": d["name"], "doctor_id": d["id"], "hospital": h["name"], "department": d.get("department"), "position": d.get("position"),
            "why": f"공식 진료 분야 '{', '.join(d['official_focus'])}' 중 질문과 겹치는 부분: {', '.join(hits)}",
            "may_not_fit": (["질문과 가장 관련 깊은 진료과와 소속 과가 다름"] if not dept_ok else []) + (["수련 중인 전임의 직책이라 담당이 자주 바뀔 수 있음"] if any(t in (d.get("position") or "") for t in TRAINEE) else []) + (["소아 진료 중심으로 적혀 있음"] if child_only else []) + d.get("cautions", []),
            "unconfirmed": d.get("uncertain", []) + (["초진 가능 여부"] if fv == "unknown" else []) + (["공식 페이지를 직접 열어 확인하지 못함"] if not ok else [])
            + ([f"해당 검사를 이 의료진이 직접 하는지({', '.join(tests)})"] if tests else []) + ([f"같은 이름의 다른 의료진이 있음: {', '.join(hos[x['hospital_id']]['name'] for x in same if x['hospital_id'] in hos)}"] if same else []),
            "hospital_clinics": clinic, "hospital_tests": tests, "first_visit": fv, "restrictions": d.get("restrictions"),
            "official_url": d.get("official_url"), "checked_on": v.get("checked_on"), "evidence_urls": v.get("evidence_urls", []),
        }
        rank = (child_only, not dept_ok, -len(asked), place, -len(hits), -len(clinic) - len(tests), {"yes": 0, "conditional": 1, "unknown": 2, "no": 3}[fv], -len(d.get("research", [])), d["name"])
        (rec if ok and fv != "no" else check).append((rank, item))
    pick = lambda xs: [i for _, i in sorted(xs, key=lambda t: t[0])]

    def few(items):
        """여러 병원을 비교할 수 있게 병원마다 돌아가며 뽑되 전체 순서는 유지한다."""
        turn, seen = [], {}
        for n, i in enumerate(items):
            seen[i["hospital"]] = seen.get(i["hospital"], 0) + 1
            turn.append((seen[i["hospital"]], n))
        return [items[n] for n in sorted(n for _, n in sorted(turn)[:limit])] if limit else items
    covered = {i["hospital"] for i in pick(rec) + pick(check)}
    return {
        "question": question, "departments": depts[:4], "recommended": few(pick(rec)), "needs_check": few(pick(check)), "excluded": excluded[:limit or None],
        "matched_total": {"recommended": len(rec), "needs_check": len(check)},
        "hospitals_without_match": [{"hospital": hos[h]["name"], "url": hos[h].get("url"), "note": "등록된 의료진 가운데 공식 진료 분야가 맞는 사람을 찾지 못함. 공식 홈페이지에서 직접 확인 필요"} for h in sorted(want) if hos[h]["name"] not in covered],
        "unknown_hospitals": unknown_h,
        "ask_before_booking": ["이 증상·질환을 이 교수님 외래에서 보는지", "초진 예약이 되는지, 대기 기간은 얼마인지", "진료의뢰서(요양급여의뢰서)가 필요한지", "이전 병원의 영상 CD와 결과지를 미리 등록해야 하는지", "필요한 검사를 이 병원에서 하는지"],
        "bring": ["진료의뢰서", "최근 검사 결과지 사본", "영상 CD와 판독지", "복용 약 목록 또는 약 봉투", "A4 한 장 요약(medwiki report로 생성)"],
        "note": "명성이나 병원 순위로 추천하지 않습니다. 확인 날짜 이후 진료 분야와 일정이 바뀌었을 수 있으니 예약 전에 병원에 확인하세요.",
    }


def to_markdown(m: dict) -> str:
    o = ["# 진료과와 의료진 찾기", "", f"해결하려는 질문: {m['question']}", "", "## 어느 진료과부터 볼까", ""]
    for d in m["departments"]:
        why = "; ".join(f"[{b['title']}] 문서와 겹침({', '.join(b['matched'][:4])})" for b in d["because"][:3])
        o.append(f"- **{d['dept']}**" + (f" — {', '.join(d['focus'])}" if d["focus"] else "") + f": {why}")
    if not m["departments"]:
        o.append("- 지식 문서에서 연결되는 진료과를 찾지 못했습니다. 가정의학과나 내과에서 먼저 상담해 방향을 정하는 방법이 있습니다.")
    for title, key in (("추천 (공식 페이지 확인됨)", "recommended"), ("확인 필요 후보 (추천 아님)", "needs_check")):
        o += ["", f"## {title}", ""]
        for i in m[key]:
            o += [f"### {i['doctor']} — {i['hospital']} {i['department'] or ''}", "", f"- 이유: {i['why']}",
                  f"- 맞지 않을 수 있는 점: {'; '.join(i['may_not_fit']) or '기록된 것 없음'}", f"- 확인되지 않은 것: {'; '.join(i['unconfirmed']) or '없음'}",
                  *([f"- 병원이 적어 둔 예약 제한: {i['restrictions']}"] if i["restrictions"] else []), f"- 공식 페이지: {i['official_url'] or '미확인'} (확인일 {i['checked_on'] or '없음'})", ""]
        if not m[key]:
            o.append("없음")
        if (rest := m["matched_total"][key] - len(m[key])) > 0:
            o.append(f"진료 분야가 겹치는 사람이 {rest}명 더 있습니다. 병원이나 지역을 정하거나 `--limit 0`으로 모두 볼 수 있습니다.")
    if m["excluded"]:
        o += ["", "## 제외한 사람과 이유", ""] + [f"- {x['doctor']} ({x['hospital']}): {x['why']}" for x in m["excluded"]]
    if m["hospitals_without_match"] or m["unknown_hospitals"]:
        o += ["", "## 맞는 사람을 찾지 못한 병원", ""] + [f"- {x['hospital']} ({x['url']}): {x['note']}" for x in m["hospitals_without_match"]] + [f"- {x}: 등록되지 않은 병원" for x in m["unknown_hospitals"]]
    o += ["", "## 예약 전에 물어볼 것", ""] + [f"- {x}" for x in m["ask_before_booking"]] + ["", "## 가져갈 것", ""] + [f"- {x}" for x in m["bring"]] + ["", m["note"], ""]
    return "\n".join(o)
