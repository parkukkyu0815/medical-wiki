"""진단 기준 평가. 참(T)/거짓(F)/미측정(U)의 Kleene 3값 논리만 쓴다.

미측정은 음성이 아니다. 결과가 U이면 '충족 안 됨'이 아니라 '판정할 수 없음'이다.
같은 규칙을 formal/ 의 Lean 모델이 증명하며, tests/test_formal.py가 진리표 일치를 확인한다.
이 결과는 기준 문장과의 대조이지 진단이 아니다.
"""
from __future__ import annotations
import re
from decimal import Decimal

from . import units
from .util import DATA, MedwikiError, parse_partial, read_json

T, F, U = "T", "F", "U"
RESULT_KO = {T: "기준 문장과 일치", F: "기준 문장과 불일치", U: "판정 불가(미측정 항목 있음)"}


def k_not(a):
    return {T: F, F: T, U: U}[a]


def k_and(a, b):
    return F if F in (a, b) else U if U in (a, b) else T


def k_or(a, b):
    return T if T in (a, b) else U if U in (a, b) else F


def k_at_least(n: int, xs) -> str:
    t, u = xs.count(T), xs.count(U)
    return T if t >= n else F if t + u < n else U


def atom_id(node: dict) -> str:
    return node["fact"] if "fact" in node else f"{node['test']}{node['op']}{node['value']}{node['unit']}"


def is_atom(node: dict) -> bool:
    return "test" in node or "fact" in node


def atoms(node: dict) -> list[dict]:
    if is_atom(node):
        return [node]
    kids = [node["not"]] if "not" in node else node.get("all") or node.get("any") or node.get("of") or []
    return [a for k in kids for a in atoms(k)]


def evaluate(node: dict, assign: dict) -> str:
    """assign에 없는 항목은 미측정이다."""
    if is_atom(node):
        return assign.get(atom_id(node), U)
    if "not" in node:
        return k_not(evaluate(node["not"], assign))
    if "all" in node:
        r = T
        for k in node["all"]:
            r = k_and(r, evaluate(k, assign))
        return r
    if "any" in node:
        r = F
        for k in node["any"]:
            r = k_or(r, evaluate(k, assign))
        return r
    if "at_least" in node:
        return k_at_least(node["at_least"], [evaluate(k, assign) for k in node["of"]])
    raise MedwikiError(f"알 수 없는 기준 형식: {sorted(node)}")


def decide(value: Decimal, comparator: str | None, op: str, bound: Decimal) -> str:
    """'<5'처럼 부등호가 붙은 결과는 확실할 때만 참/거짓으로 본다."""
    ops = {">=": lambda v: v >= bound, ">": lambda v: v > bound, "<": lambda v: v < bound, "<=": lambda v: v <= bound}
    if not comparator:
        return T if ops[op](value) else F
    upper = comparator in ("<", "<=")  # 실제 값이 value 이하
    if op in (">=", ">"):
        if upper:
            return F if value < bound or (value == bound and (op == ">" or comparator == "<")) else U
        return T if value > bound or (value == bound and (op == ">=" or comparator == ">")) else U
    if upper:
        return T if value < bound or (value == bound and (op == "<=" or comparator == "<")) else U
    return F if value > bound or (value == bound and (op == "<" or comparator == ">")) else U


def library() -> dict:
    return {c["id"]: c for c in read_json(DATA / "criteria.json")["criteria"]}


# 기립 변화량이 결과지에 없으면 같은 날 같은 기관의 누운 값과 선 값에서 계산한다.
ORTHOSTATIC = {"orthostatic_hr_increase": ("heart_rate", 1), "orthostatic_sbp_drop": ("sbp", -1), "orthostatic_dbp_drop": ("dbp", -1)}
LYING, STANDING = re.compile(r"누운|누워|앙와|supine|lying", re.I), re.compile(r"기립|일어|서서|선\s*자세|경사|standing|upright|tilt", re.I)


def derive_orthostatic(events: list[dict]) -> list[dict]:
    """계산으로 얻은 임시 사건. 원장에는 넣지 않으며 derived_from에 원래 측정값을 남긴다."""
    from .store import event_date
    groups: dict = {}
    for e in events:
        d = e["data"]
        if e["type"] != "test_result" or "value" not in d or d.get("comparator") or len(event_date(e) or "") < 10:
            continue
        side = "lie" if LYING.search(d.get("posture", "")) else "stand" if STANDING.search(d.get("posture", "")) else None
        if side:
            groups.setdefault((event_date(e)[:10], e.get("institution", ""), d.get("test_key")), {"lie": [], "stand": []})[side].append(e)
    out = []
    for (day, inst, key), g in groups.items():
        for name, (base, sign) in ORTHOSTATIC.items():
            if key != base or len(g["lie"]) != 1 or not g["stand"]:  # 누운 값이 여럿이면 임의로 고르지 않는다
                continue
            unit = units.catalog()[base]["unit"]
            val = lambda e: units.convert(base, e["data"]["value"], e["data"].get("unit", ""))
            try:
                lie = g["lie"][0]
                stand = max(g["stand"], key=lambda e: sign * val(e))
                diff = sign * (val(stand) - val(lie))
            except (MedwikiError, ValueError):
                continue
            out.append({"id": f"derived:{lie['id']}+{stand['id']}", "type": "test_result", "title": name, "dates": {"performed": day}, "institution": inst,
                        "data": {"name": name, "test_key": name, "value": str(diff), "unit": unit}, "derived_from": [lie["id"], stand["id"]]})
    return out


def assign_from_events(expr: dict, events: list[dict], facts: dict | None = None, asof: str | None = None):
    """가장 최근의 유효한 측정값으로 각 조건을 채운다. 사용한 사건을 함께 돌려준다."""
    facts, assign, used, notes = facts or {}, {}, {}, []
    from .store import event_date, sort_key
    direct = {(e["data"].get("test_key"), event_date(e)) for e in events if e["type"] == "test_result"}
    derived = [e for e in derive_orthostatic(events) if (e["data"]["test_key"], event_date(e)) not in direct]
    events = list(events) + derived
    for a in atoms(expr):
        aid = atom_id(a)
        if "fact" in a:
            v = facts.get(a["fact"])
            if v is not None:
                if v not in (True, False):
                    raise MedwikiError(f"사실 값은 true/false만 가능: {a['fact']}")
                assign[aid] = T if v else F
            continue
        cand = [e for e in events if e["type"] == "test_result" and e["data"].get("test_key") == a["test"] and "value" in e["data"] and event_date(e)]
        if asof:
            cand = [e for e in cand if parse_partial(event_date(e))[0] <= asof]
        for e in reversed(sorted(cand, key=sort_key)):
            try:
                v = units.convert(a["test"], e["data"]["value"], e["data"].get("unit", ""), a["unit"])
            except (MedwikiError, ValueError):
                notes.append(f"{e['id']}: 단위를 바꿀 수 없어 사용하지 않음")
                continue
            assign[aid] = decide(v, e["data"].get("comparator"), a["op"], Decimal(a["value"]))
            used[aid] = e["id"]
            if e.get("derived_from"):
                notes.append(f"{a.get('label', aid)}: 누운 값과 선 값의 차이 {e['data']['value']} {e['data']['unit']}을(를) 프로그램이 계산해 사용")
            break
    return assign, used, notes


def report(cid: str, events: list[dict], facts: dict | None = None, asof: str | None = None) -> dict:
    lib = library()
    if cid not in lib:
        raise MedwikiError(f"등록되지 않은 기준: {cid} (등록: {', '.join(lib)})")
    c = lib[cid]
    assign, used, notes = assign_from_events(c["expr"], events, facts, asof)
    result = evaluate(c["expr"], assign)
    by_id = {atom_id(a): a for a in atoms(c["expr"])}
    split = lambda i: i.removeprefix("derived:").split("+") if i else []
    dates, basis = {}, {x for i in used.values() for x in split(i)}
    for e in events:
        if e["id"] in basis:
            from .store import event_date
            dates[e["id"]] = event_date(e)
    if len(set(dates.values())) > 1:
        notes.append("서로 다른 날의 결과를 함께 사용함: " + ", ".join(sorted(set(dates.values()))))
    return {
        "criterion": cid, "name": c["name"], "version": c["version"], "result": result, "result_ko": RESULT_KO[result],
        "atoms": [{"id": i, "label": a.get("label", i), "value": assign.get(i, U), "events": split(used.get(i))} for i, a in by_id.items()],
        "missing": [by_id[i].get("label", i) for i in by_id if assign.get(i, U) == U],
        "source": c["source"], "limits": c["limits"], "notes": notes,
        "disclaimer": "기준 문장과 기록을 대조한 결과이며 진단이 아니다. 진단은 의료진이 한다.",
    }
