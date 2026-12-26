"""검사 결과 비교. 숫자를 견주기 전에 비교해도 되는 조건인지부터 평가한다."""
from __future__ import annotations
from decimal import Decimal

from . import units
from .store import Repo, event_date, normalized_value, sort_key
from .util import MedwikiError, rounded_or_none, table

FACTORS = {
    "method": "검사 방법", "protocol": "프로토콜", "device": "장비", "specimen": "검체", "posture": "자세", "fasting": "공복 여부",
    "setting": "측정 장소", "unit": "단위", "ref": "참고 범위", "institution": "기관", "medications_at_test": "검사 당시 약",
}
# 이 조건이 다르면 수치 차이를 몸의 변화로 읽기 어렵다.
CRITICAL = {"method", "protocol", "device", "specimen", "posture", "fasting", "setting"}


def _get(ev, f):
    d = ev["data"]
    if f == "institution":
        return ev.get("institution")
    if f == "device":
        dev = d.get("device") or {}
        if dev.get("status") != "confirmed":
            return None
        return " ".join(x for x in (dev.get("manufacturer"), dev.get("name"), dev.get("model"), dev.get("software")) if x) or None
    if f == "ref":
        ref = d.get("ref") or {}
        return "~".join(x for x in (ref.get("low"), ref.get("high")) if x) or ref.get("text")
    if f == "fasting":
        return None if d.get("fasting") in (None, "unknown") else d["fasting"]
    if f == "unit":
        return units.ucum(d.get("unit", "")) or None
    return d.get(f)


def comparability(a: dict, b: dict) -> dict:
    same, diff, unknown = [], [], []
    for f, ko in FACTORS.items():
        x, y = _get(a, f), _get(b, f)
        if x is None or y is None:
            k = a["data"].get("test_key")
            matters = {"posture": k in _POSTURE, "protocol": k in _POSTURE, "setting": k in _POSTURE, "fasting": k in _FASTING}.get(f, True)
            if f in CRITICAL and (matters or x is not None or y is not None):
                unknown.append(ko)
        elif x == y:
            same.append(ko)
        else:
            diff.append({"factor": ko, "a": x, "b": y, "critical": f in CRITICAL})
    crit = [d["factor"] for d in diff if d["critical"]]
    level = "직접 비교 부적절" if crit else "조건 미확인 상태의 참고 비교" if unknown else "비교 가능"
    return {"level": level, "same": same, "different": diff, "unknown": unknown}


_POSTURE = {"sbp", "dbp", "heart_rate", "reflux_time", "orthostatic_hr_increase", "orthostatic_sbp_drop", "orthostatic_dbp_drop"}
_FASTING = {"glucose_fasting", "triglyceride", "ldl_cholesterol", "total_cholesterol"}


def group(ev: dict) -> tuple:
    """같은 항목끼리 견주되, 자세가 중요한 측정값은 자세가 다르면 다른 줄로 본다(누운 값과 선 값을 '이전/최근'으로 놓지 않는다)."""
    k = ev["data"].get("test_key") or ev["data"]["name"]
    return (k, ev["data"].get("posture") or "") if k in _POSTURE else (k, "")


def pair(a: dict, b: dict) -> dict:
    """a가 이전, b가 나중."""
    va, vb = normalized_value(a), normalized_value(b)
    out = {"test": b["data"]["name"], "a": _brief(a), "b": _brief(b), "comparability": comparability(a, b), "change": None}
    if va and vb:
        if a["data"].get("comparator") or b["data"].get("comparator"):
            out["change_note"] = "'<' 같은 부등호가 붙은 결과라 차이를 계산하지 않음"
        else:
            x, y = Decimal(units.convert(a["data"]["test_key"], a["data"]["value"], a["data"].get("unit", ""))), Decimal(units.convert(b["data"]["test_key"], b["data"]["value"], b["data"].get("unit", "")))
            out["change"] = {"unit": vb[1], "from": va[0], "to": vb[0], "diff": rounded_or_none(y - x, 3), "percent": rounded_or_none((y - x) / x * 100, 1) if x else None}
    else:
        out["change_note"] = "표준 단위로 바꿀 수 없어 차이를 계산하지 않음"
    return out


def _brief(ev):
    d = ev["data"]
    nv = normalized_value(ev)
    return {"event": ev["id"], "date": event_date(ev), "institution": ev.get("institution"), "value": (d.get("comparator") or "") + d.get("value", d.get("value_text", "")),
            "unit": d.get("unit", ""), "normalized": f"{nv[0]} {nv[1]}" if nv else None, "in_ref": in_ref(ev), "flag": d.get("flag")}


def in_ref(ev) -> str:
    """결과지에 인쇄된 참고 범위와의 관계. 범위가 없으면 판단하지 않는다."""
    d, ref = ev["data"], ev["data"].get("ref") or {}
    if "value" not in d or not ({"low", "high"} & set(ref)) or (ref.get("unit") and units.ucum(ref["unit"]) != units.ucum(d.get("unit", ""))):
        return "참고 범위 없음"
    v, c = Decimal(d["value"]), d.get("comparator")
    if "low" in ref and v < Decimal(ref["low"]) and c not in (">", ">="):
        return "범위 아래"
    if "high" in ref and v > Decimal(ref["high"]) and c not in ("<", "<="):
        return "범위 위"
    if c:
        return "범위 안" if (c in ("<", "<=") and "low" not in ref) or (c in (">", ">=") and "high" not in ref) else "판단 불가"
    return "범위 안"


def results(r: Repo, key: str | None = None) -> list[dict]:
    evs = [e for e in r.events("test_result") if "value" in e["data"] or "value_text" in e["data"]]
    if key:
        k = key if key in units.catalog() else units.find_test(key)
        evs = [e for e in evs if (k and e["data"].get("test_key") == k) or (not k and e["data"]["name"] == key)]
    return evs


def series(r: Repo, key: str) -> dict:
    evs = results(r, key)
    if not evs:
        raise MedwikiError(f"기록에 없는 검사: {key}")
    lines: dict = {}
    for e in evs:
        lines.setdefault(group(e), []).append(e)
    return {"test": evs[-1]["data"]["name"], "points": [_brief(e) for e in evs], "pairs": [pair(a, b) for xs in lines.values() for a, b in zip(xs, xs[1:])]}


def latest_vs_previous(r: Repo, date: str | None = None) -> dict:
    """가장 최근(또는 지정한) 날의 결과를 항목마다 그 직전 결과와 비교한다."""
    evs = [e for e in results(r) if event_date(e)]
    if not evs:
        raise MedwikiError("날짜가 있는 검사 결과가 없습니다")
    day = date or event_date(max(evs, key=sort_key))[:10]
    today_, pairs, first = [e for e in evs if event_date(e)[:10] == day], [], []
    if not today_:
        raise MedwikiError(f"{day}의 검사 결과가 없습니다")
    for e in today_:
        prev = [p for p in evs if group(p) == group(e) and event_date(p)[:10] < day]
        (pairs.append(pair(prev[-1], e)) if prev else first.append(_brief(e) | {"test": e["data"]["name"]}))
    return {"date": day, "pairs": pairs, "first_time": first}


def pairs_table(pairs) -> str:
    rows = []
    for p in pairs:
        c, cmp_ = p["change"], p["comparability"]
        diff = f"{c['diff']} {c['unit']} ({c['percent']}%)" if c else p.get("change_note", "")
        why = "; ".join([f"{d['factor']}: {d['a']} → {d['b']}" for d in cmp_["different"]] + ([f"미확인: {', '.join(cmp_['unknown'])}"] if cmp_["unknown"] else []))
        rows.append([p["test"], f"{p['a']['value']} {p['a']['unit']} ({p['a']['date']})", f"{p['b']['value']} {p['b']['unit']} ({p['b']['date']})", diff,
                     f"{p['a']['in_ref']} → {p['b']['in_ref']}", cmp_["level"], why])
    return table(["검사", "이전", "최근", "차이", "결과지 참고 범위", "비교 가능성", "조건 차이"], rows)


def svg(r: Repo, key: str) -> str:
    """외부 라이브러리 없이 그리는 추세 그림. 조건이 다른 점은 선으로 잇지 않는다."""
    evs = [e for e in results(r, key) if normalized_value(e) and event_date(e) and len(event_date(e)) >= 7]
    if not evs:
        raise MedwikiError("그릴 수 있는 결과가 없습니다")
    from datetime import date as D
    from html import escape
    from .util import parse_partial
    pts = [(D.fromisoformat(parse_partial(event_date(e))[0]).toordinal(), float(normalized_value(e)[0]), e) for e in evs]
    x0, x1 = pts[0][0], pts[-1][0]
    ys = [p[1] for p in pts]
    lo, hi = min(ys), max(ys)
    pad = (hi - lo) * 0.2 or abs(hi) * 0.1 or 1
    lo, hi = lo - pad, hi + pad
    X = lambda v: 70 + (v - x0) / (x1 - x0 or 1) * 540
    Y = lambda v: 210 - (v - lo) / (hi - lo) * 160
    unit = normalized_value(evs[0])[1]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 270" font-family="sans-serif" font-size="12"><rect width="680" height="270" fill="#fff"/>',
         f'<text x="20" y="24" font-size="15" fill="#1f2937">{escape(evs[-1]["data"]["name"])} ({escape(unit)})</text>', '<line x1="60" y1="210" x2="630" y2="210" stroke="#9ca3af"/>']
    for (xa, ya, a), (xb, yb, b) in zip(pts, pts[1:]):
        dash = "" if comparability(a, b)["level"] != "직접 비교 부적절" else None
        if dash is not None:
            o.append(f'<line x1="{X(xa):.1f}" y1="{Y(ya):.1f}" x2="{X(xb):.1f}" y2="{Y(yb):.1f}" stroke="#2563eb" stroke-width="2"/>')
    for x, y, e in pts:
        o.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="4" fill="#2563eb"/><text x="{X(x):.1f}" y="{Y(y) - 10:.1f}" text-anchor="middle" fill="#111827">{escape((e["data"].get("comparator") or "") + normalized_value(e)[0])}</text>'
                 f'<text x="{X(x):.1f}" y="228" text-anchor="middle" fill="#4b5563">{escape(event_date(e)[:10])}</text>')
    o.append('<text x="20" y="256" fill="#6b7280">선이 끊긴 구간은 장비·방법·자세 등 조건이 달라 직접 비교하기 어렵습니다.</text></svg>')
    return "".join(o)
