"""Lean 모델에서 출력한 진리표(formal/truth_table.txt)와 Python 구현을 한 줄도 빠짐없이 견준다."""
import itertools
import os
import shutil
import subprocess
import sys

import pytest
from conftest import ROOT
from hypothesis import given, strategies as st
from medwiki import criteria, smt, validate
from medwiki.criteria import F, T, U, k_and, k_at_least, k_not, k_or

LINES = [l.split(" ") for l in (ROOT / "formal/truth_table.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
STATE = {"confirmed": "confirmed", "suspected": "suspected", "ruledOut": "ruled_out", "resolved": "resolved"}


def python_table():
    v = (T, F, U)
    out = [["not", a, k_not(a)] for a in v]
    out += [["and", a + b, k_and(a, b)] for a in v for b in v] + [["or", a + b, k_or(a, b)] for a in v for b in v]
    seen = {(l[1], len(l[2])) for l in LINES if l[0] == "atleast"}
    out += [["atleast", n, "".join(xs), k_at_least(int(n), list(xs))] for n, size in sorted(seen) for xs in itertools.product(v, repeat=size)]
    for cid, c in criteria.library().items():
        ids = list(dict.fromkeys(criteria.atom_id(a) for a in criteria.atoms(c["expr"])))
        out.append(["criterion", cid, str(len(ids)), "".join(criteria.evaluate(c["expr"], dict(zip(ids, xs))) for xs in itertools.product(v, repeat=len(ids)))])
    out += [["accepts", s, str(validate.accepts_result(s)).lower()] for s in ("planned", "completed", "cancelled")]
    out += [["consistent", a, b, str(validate.exclusive_ok([STATE[a], STATE[b]])).lower()] for a in STATE for b in STATE]
    return out


def test_every_line_matches():
    py = python_table()
    assert sorted(map(tuple, LINES)) == sorted(map(tuple, py))
    assert len(LINES) == len(py) > 700
    assert sum(len(l[3]) for l in LINES if l[0] == "criterion") == sum(3 ** int(l[2]) for l in LINES if l[0] == "criterion")


def test_generated_lean_criteria_are_current():
    assert subprocess.run([sys.executable, "scripts/gen_lean_criteria.py", "--check"], cwd=ROOT).returncode == 0


@pytest.mark.skipif(not (shutil.which("lake") or os.environ.get("CI_LEAN")), reason="lake가 없음: CI의 lean 작업에서 실행한다")
def test_truth_table_is_what_lean_prints():
    r = subprocess.run(["lake", "exe", "truthtable"], cwd=ROOT / "formal", capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout == (ROOT / "formal/truth_table.txt").read_text(encoding="utf-8")


def test_no_sorry_or_custom_axiom_in_lean_sources():
    for p in (ROOT / "formal").rglob("*.lean"):
        if ".lake" not in p.parts:
            code = [l.split("--")[0] for l in p.read_text(encoding="utf-8").splitlines()]
            assert not any(w in l.split() for l in code for w in ("sorry", "axiom", "admit")), p


def test_z3_proves_all_criteria():
    pytest.importorskip("z3")
    fs = smt.prove()
    assert len(fs) == 4 * len(criteria.library()) and all(f.status == "PASS" for f in fs), [f.message for f in fs if f.status != "PASS"]


def test_z3_finds_a_real_bug():
    """미측정을 음성으로 취급하는 셈인 모순된 기준을 넣으면 증명이 실패해야 한다."""
    pytest.importorskip("z3")
    bad = {"never": {"expr": {"all": [{"fact": "a"}, {"not": {"fact": "a"}}]}}}
    assert any(f.status == "FAIL" for f in smt.prove(bad))


def test_z3_missing_is_unverified(monkeypatch):
    monkeypatch.setitem(sys.modules, "z3", None)
    assert [f.status for f in smt.prove()] == ["UNVERIFIED"]


V = st.sampled_from([T, F, U])


@given(st.lists(V, max_size=6), st.integers(0, 6), st.data())
def test_more_information_never_flips_a_verdict(xs, n, data):
    ys = [data.draw(V) if x == U else x for x in xs]
    a, b = k_at_least(n, xs), k_at_least(n, ys)
    assert a == U or a == b
