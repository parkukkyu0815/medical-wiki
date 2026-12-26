"""원장에서 Markdown 위키를 다시 만든다. wiki/는 언제든 지우고 재생성할 수 있으며 손으로 고치지 않는다."""
from __future__ import annotations
from collections import defaultdict

from . import compare
from .store import ASSERTION_KO, TYPE_KO, Repo, event_date, normalized_value
from .util import md_escape, read_json, table, write_text
from .validate import hypotheses, med_status, order_status

HEAD = "<!-- 자동 생성: python3 -m medwiki wiki. 직접 고치지 마세요. -->\n"
CLINICAL_KO = {"confirmed": "확진", "suspected": "의심", "ruled_out": "배제", "resolved": "회복"}
ORDER_KO = {"planned": "예정", "completed": "시행", "cancelled": "취소"}
ACTION_KO = {"start": "시작", "stop": "중단", "resume": "재개", "change": "변경", "taking": "복용 중"}


def _src(r: Repo, ev) -> str:
    s = r.sources.get(ev["source"]["id"], {})
    return f"{s.get('title', '?')}" + (f" {ev['source']['page']}쪽" if ev["source"].get("page") else "") + f" ({ev['id']})"


def describe(ev) -> str:
    d, t = ev["data"], ev["type"]
    if t == "test_result":
        v = ((d.get("comparator") or "") + d["value"] + " " + d.get("unit", "")).strip() if "value" in d else d.get("value_text", "")
        return f"{d['name']} {v} [{compare.in_ref(ev)}]" if "value" in d else f"{d['name']} {v}"
    if t == "condition":
        return f"{d['name']} — {CLINICAL_KO[d['clinical_status']]}"
    if t == "test_order":
        return f"{d['name']} — {ORDER_KO[d['status']]}" + (f" ({d['reason']})" if d.get("reason") else "")
    if t in ("medication", "supplement"):
        return " ".join(x for x in (d["name"], d.get("dose", ""), d.get("frequency", ""), "—", ACTION_KO[d["action"]]) if x)
    if t == "allergy":
        return f"{d['substance']} — " + {"present": "있음", "absent": "없음", "suspected": "의심"}[d["status"]] + (f", {d['reaction']}" if d.get("reaction") else "")
    if t in ("symptom", "symptom_episode"):
        return ", ".join(x for x in (d["name"], f"강도 {d['severity_0_10']}/10" if "severity_0_10" in d else "", d.get("duration", ""), d.get("triggers", ""), "함께: " + "·".join(d["associated"]) if d.get("associated") else "") if x)
    if t == "imaging_report":
        return f"{d['name']}: {d.get('impression') or d.get('findings') or ''}"
    if t == "clinician_statement":
        return d["statement"]
    if t == "open_issue":
        return f"{d['question']} — " + {"open": "미해결", "resolved": "해결"}[d["status"]]
    return ev["title"] + (": " + "; ".join(f"{v}" for v in d.values() if isinstance(v, (str, int))) if d else "")


def when(ev) -> str:
    return event_date(ev) or ev["dates"].get("as_stated") or "날짜 모름"


def pages(r: Repo) -> dict[str, str]:
    evs, p = r.events(), {}
    gone_r, gone_s = r.retracted, r.superseded
    row = lambda e: [when(e), TYPE_KO[e["type"]], describe(e), ASSERTION_KO[e["assertion"]], e.get("institution", ""), _src(r, e)]
    p["timeline.md"] = "# 전체 시간표\n\n" + table(["날짜", "종류", "내용", "근거 성격", "기관", "출처"], [row(e) for e in reversed(evs)]) + "\n"
    bykey = defaultdict(list)
    for e in compare.results(r):
        bykey[e["data"].get("test_key") or e["data"]["name"]].append(e)
    out = ["# 검사 결과", "", "숫자는 원본 단위 그대로이고, 괄호 안은 표준 단위로 바꾼 값입니다.", ""]
    for k, es in sorted(bykey.items(), key=lambda kv: kv[1][-1]["data"]["name"]):
        rows = []
        for e in es:
            nv = normalized_value(e)
            d = e["data"]
            dev = d.get("device") or {}
            v = (d.get("comparator") or "") + d.get("value", d.get("value_text", "")) + " " + d.get("unit", "")
            rows.append([when(e), v + (f" ({nv[0]} {nv[1]})" if nv and nv[0] != d["value"] else ""), (d.get("ref") or {}).get("text") or "~".join(x for x in ((d.get("ref") or {}).get("low", ""), (d.get("ref") or {}).get("high", ""))), compare.in_ref(e),
                         e.get("institution", ""), " ".join(x for x in (dev.get("manufacturer", ""), dev.get("model", "")) if x) + {"uncertain": " (불확실)", "unknown": "미확인", "confirmed": ""}[dev.get("status", "unknown")], _src(r, e)])
        out += [f"## {es[-1]['data']['name']}", "", table(["날짜", "값", "참고 범위", "범위 대비", "기관", "장비", "출처"], rows), ""]
        for a, b in zip(es, es[1:]):
            c = compare.comparability(a, b)
            if c["different"]:
                out.append(f"- {when(a)} → {when(b)}: {c['level']} (" + ", ".join(f"{x['factor']} 다름" for x in c["different"]) + ")")
        out.append("")
    img = r.events("imaging_report")
    if img:
        out += ["## 영상 판독", "", table(["날짜", "검사", "판독 요지", "기관", "출처"], [[when(e), e["data"]["name"], e["data"].get("impression") or e["data"].get("findings", ""), e.get("institution", ""), _src(r, e)] for e in img]), ""]
    p["labs.md"] = "\n".join(out)
    meds = med_status(r)
    p["medications.md"] = "# 약과 영양제\n\n## 지금 복용\n\n" + table(["이름", "마지막 기록", "용량·횟수", "출처"], [[m["name"], when(m["last"]), " ".join(x for x in (m["last"]["data"].get("dose", ""), m["last"]["data"].get("frequency", "")) if x), _src(r, m["last"])] for m in meds.values() if m["active"]]) + \
        "\n\n## 복용 이력\n\n" + table(["날짜", "내용", "이유", "출처"], [[when(e), describe(e), e["data"].get("reason", ""), _src(r, e)] for m in meds.values() for e in m["log"]]) + \
        "\n\n## 알레르기와 부작용\n\n" + table(["내용", "근거 성격", "출처"], [[describe(e), ASSERTION_KO[e["assertion"]], _src(r, e)] for e in r.events("allergy", "adverse_reaction")]) + "\n"
    p["symptoms.md"] = "# 증상\n\n본인이 겪은 대로 적은 기록이며 진단이 아닙니다.\n\n" + table(["날짜", "증상", "상황", "함께 온 증상", "출처"], [[when(e), describe(e), e["data"].get("posture", ""), ", ".join(e["data"].get("associated", [])), _src(r, e)] for e in reversed(r.events("symptom", "symptom_episode"))]) + "\n"
    p["conditions.md"] = "# 질환·수술·가족력\n\n확진, 의심, 배제를 구분합니다.\n\n" + table(["날짜", "종류", "내용", "근거 성격", "출처"], [[when(e), TYPE_KO[e["type"]], describe(e), ASSERTION_KO[e["assertion"]], _src(r, e)] for e in r.events("condition", "procedure", "hospitalization", "family_history", "immunization")]) + "\n"
    p["visits.md"] = "# 진료와 의료진 소견\n\n" + table(["날짜", "종류", "내용", "근거 성격", "기관", "출처"], [row(e) for e in reversed(r.events("encounter", "clinician_statement", "visit_outcome", "appointment", "prescription"))]) + "\n"
    orders = order_status(r)
    p["open-issues.md"] = "# 미해결 문제와 검사 일정\n\n## 미해결 문제\n\n" + table(["문제", "처음 기록", "출처"], [[e["data"]["question"], when(e), _src(r, e)] for e in r.events("open_issue") if e["data"]["status"] == "open"]) + \
        "\n\n## 검사 일정\n\n" + table(["예정일", "검사", "상태", "출처"], [[when(e), e["data"]["name"], ORDER_KO[orders.get(e["id"], e["data"]["status"])], _src(r, e)] for e in r.events("test_order")]) + \
        "\n\n## 검토 중인 가설 (사실이 아님)\n\n" + table(["번호", "가설", "상태", "불확실성", "지지", "반대"], [[h["id"], h["title"], h["status"], h["certainty"], len(h["supporting"]), len(h.get("opposing", []))] for h in hypotheses(r)]) + "\n"
    evs_all = r.all_events
    p["corrections.md"] = "# 정정과 철회 이력\n\n이전 기록은 지우지 않고 남깁니다.\n\n" + table(["이전 기록", "상태", "대체한 기록", "이유"],
        [[describe(evs_all[o]) + f" ({o})", "정정됨", describe(evs_all[n]) + f" ({n})", evs_all[n].get("change_reason", "")] for o, n in gone_s.items() if o in evs_all] +
        [[describe(evs_all[o]) + f" ({o})", "철회됨", "", w] for o, w in gone_r.items() if o in evs_all]) + "\n"
    q = [i for i in read_json(r.root / "analysis/review-queue.json", {"items": []})["items"] if i["status"] == "open"]
    p["index.md"] = f"# 개인 건강 위키 ({r.patient_id})\n\n유효 기록 {len(evs)}건, 정정 {len(gone_s)}건, 철회 {len(gone_r)}건, 출처 {len(r.sources)}건. 원장 판 `{r.head[:12]}`\n\n" + "\n".join(
        f"- [{t}]({f})" for f, t in (("timeline.md", "전체 시간표"), ("labs.md", "검사 결과"), ("symptoms.md", "증상"), ("medications.md", "약·영양제·알레르기"), ("conditions.md", "질환·수술·가족력"), ("visits.md", "진료와 소견"), ("open-issues.md", "미해결 문제·검사 일정·가설"), ("corrections.md", "정정 이력"))) + \
        f"\n\n재검토가 필요한 이전 분석: {len(q)}건\n" + "".join(f"- {md_escape(i['target'])}: {md_escape(i['reason'])} ({md_escape(i['detail'])})\n" for i in q)
    return {k: HEAD + v for k, v in p.items()}


def build(r: Repo, check=False) -> list[str]:
    """check=True이면 쓰지 않고, 원장과 어긋난 페이지 이름만 돌려준다."""
    want, d = pages(r), r.root / "wiki"
    stale = [n for n, t in want.items() if not (d / n).exists() or (d / n).read_text(encoding="utf-8") != t]
    if not check:
        for n in stale:
            write_text(d / n, want[n])
    return stale
