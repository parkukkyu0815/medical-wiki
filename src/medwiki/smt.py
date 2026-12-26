"""Z3로 진단 기준의 성질을 모든 경우에 대해 확인한다. Z3가 없으면 UNVERIFIED다.

3값을 (참으로 확인됨 t, 거짓으로 확인됨 f) 두 비트로 나타낸다. t와 f가 둘 다 0이면 미측정이다.
"""
from __future__ import annotations
from . import criteria
from .util import FAIL, PASS, UNVERIFIED, Finding


def _enc(z3, node, env):
    if criteria.is_atom(node):
        return env[criteria.atom_id(node)]
    if "not" in node:
        t, f = _enc(z3, node["not"], env)
        return f, t
    kids = [_enc(z3, k, env) for k in node.get("all") or node.get("any") or node["of"]]
    if "all" in node:
        return z3.And(*[t for t, _ in kids]), z3.Or(*[f for _, f in kids])
    if "any" in node:
        return z3.Or(*[t for t, _ in kids]), z3.And(*[f for _, f in kids])
    n = node["at_least"]
    ts, nf = z3.Sum([z3.If(t, 1, 0) for t, _ in kids]), z3.Sum([z3.If(f, 0, 1) for _, f in kids])
    return ts >= n, nf < n


def prove(lib: dict | None = None) -> list[Finding]:
    try:
        import z3
    except ImportError:
        return [Finding("smt", UNVERIFIED, "z3-solver가 설치되지 않아 증명을 실행하지 못함")]
    out = []
    for cid, c in (lib or criteria.library()).items():
        ids = sorted({criteria.atom_id(a) for a in criteria.atoms(c["expr"])})
        mk = lambda p: {i: (z3.Bool(f"{p}t:{i}"), z3.Bool(f"{p}f:{i}")) for i in ids}
        a, b = mk("a"), mk("b")
        ok = lambda e: z3.And(*[z3.Not(z3.And(t, f)) for t, f in e.values()])
        more = z3.And(*[z3.And(z3.Implies(a[i][0], b[i][0]), z3.Implies(a[i][1], b[i][1])) for i in ids])
        (at, af), (bt, bf) = _enc(z3, c["expr"], a), _enc(z3, c["expr"], b)
        none = z3.And(*[z3.And(z3.Not(t), z3.Not(f)) for t, f in a.values()])
        goals = {
            "참과 거짓이 동시에 나오지 않음": z3.And(ok(a), at, af),
            "정보가 늘어도 이미 나온 참·거짓이 뒤집히지 않음(미측정은 음성이 아님)": z3.And(ok(a), ok(b), more, z3.Or(z3.And(at, z3.Not(bt)), z3.And(af, z3.Not(bf)))),
            "아무것도 측정하지 않으면 충족도 불충족도 아님": z3.And(none, z3.Or(at, af)),
        }
        for name, negated in goals.items():
            s = z3.Solver()
            s.add(negated)
            r = s.check()
            out.append(Finding("smt", PASS if r == z3.unsat else FAIL if r == z3.sat else UNVERIFIED, f"{cid}: {name}" + (f" — 반례 {s.model()}" if r == z3.sat else ""), cid))
        s = z3.Solver()
        s.add(ok(a), at)
        out.append(Finding("smt", PASS if s.check() == z3.sat else FAIL, f"{cid}: 충족되는 경우가 실제로 있음(항상 거짓인 기준이 아님)", cid))
    return out
