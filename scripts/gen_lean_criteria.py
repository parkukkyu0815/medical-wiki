#!/usr/bin/env python3
"""src/medwiki/data/criteria.json의 실제 조건식을 Lean 코드로 옮긴다(formal/MedWiki/Library.lean). --check는 어긋남만 확인한다."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from medwiki import criteria  # noqa: E402


def lean(node, ids):
    if criteria.is_atom(node):
        return f"(.atom {ids.index(criteria.atom_id(node))})"
    if "not" in node:
        return f"(.neg {lean(node['not'], ids)})"
    kids = node.get("all") or node.get("any") or node["of"]
    lst = ".nil"
    for k in reversed(kids):
        lst = f"(.cons {lean(k, ids)} {lst})"
    return f"(.all {lst})" if "all" in node else f"(.any {lst})" if "any" in node else f"(.atLeast {node['at_least']} {lst})"


def atom_ids(expr):
    return list(dict.fromkeys(criteria.atom_id(a) for a in criteria.atoms(expr)))


def source():
    o = ["import MedWiki.Criteria", "/-! 자동 생성: scripts/gen_lean_criteria.py. 직접 고치지 말 것. -/", "namespace MedWiki", ""]
    names = []
    for cid, c in criteria.library().items():
        ids, name = atom_ids(c["expr"]), "c_" + cid.replace("-", "_")
        names.append((cid, len(ids), name))
        o += [f"/-- {c['name']}. 조건 순서: {' / '.join(ids)} -/", f"def {name} : Crit := {lean(c['expr'], ids)}", "",
              f"/-- 아무것도 측정하지 않으면 판정할 수 없다. -/", f"theorem {name}_unmeasured : {name}.eval (fun _ => .u) = .u := by rfl", ""]
    o += ["def library : List (String × Nat × Crit) := [" + ", ".join(f'("{a}", {b}, {n})' for a, b, n in names) + "]", "", "end MedWiki", ""]
    return "\n".join(o)


if __name__ == "__main__":
    p = ROOT / "formal/MedWiki/Library.lean"
    if "--check" in sys.argv:
        sys.exit(0 if p.exists() and p.read_text(encoding="utf-8") == source() else "Library.lean이 criteria.json과 다릅니다. scripts/gen_lean_criteria.py를 실행하세요")
    p.write_text(source(), encoding="utf-8")
    print("wrote", p)
