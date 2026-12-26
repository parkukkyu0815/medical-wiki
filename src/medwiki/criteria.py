"""진단 기준 평가. 참(T)/거짓(F)/미측정(U)의 Kleene 3값 논리만 쓴다.

미측정은 음성이 아니다. 결과가 U이면 '충족 안 됨'이 아니라 '판정할 수 없음'이다.
같은 규칙을 formal/ 의 Lean 모델이 증명하며, tests/test_formal.py가 진리표 일치를 확인한다.
이 결과는 기준 문장과의 대조이지 진단이 아니다.
"""
from __future__ import annotations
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


def assign_from_events(expr: dict, events: list[dict], facts: dict | None = None, asof: str | None = None):
    """가장 최근의 유효한 측정값으로 각 조건을 채운다. 사용한 사건을 함께 돌려준다."""
    facts, assign, used, notes = facts or {}, {}, {}, []
    from .store import event_date, sort_key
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
        for e in sorted(cand, key=sort_key, reverse=True):
            try:
                v = units.convert(a["test"], e["data"]["value"], e["data"].get("unit", ""), a["unit"])
            except (MedwikiError, ValueError):
                notes.append(f"{e['id']}: 단위를 바꿀 수 없어 사용하지 않음")
                continue
            assign[aid] = decide(v, e["data"].get("comparator"), a["op"], Decimal(a["value"]))
            used[aid] = e["id"]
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
    dates = {}
    for e in events:
        if e["id"] in used.values():
            from .store import event_date
            dates[e["id"]] = event_date(e)
    if len(set(dates.values())) > 1:
        notes.append("서로 다른 날의 결과를 함께 사용함: " + ", ".join(sorted(set(dates.values()))))
    return {
        "criterion": cid, "name": c["name"], "version": c["version"], "result": result, "result_ko": RESULT_KO[result],
        "atoms": [{"id": i, "label": a.get("label", i), "value": assign.get(i, U), "event": used.get(i)} for i, a in by_id.items()],
        "missing": [by_id[i].get("label", i) for i in by_id if assign.get(i, U) == U],
        "source": c["source"], "limits": c["limits"], "notes": notes,
        "disclaimer": "기준 문장과 기록을 대조한 결과이며 진단이 아니다. 진단은 의료진이 한다.",
    }
