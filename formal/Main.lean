import MedWiki
open MedWiki

def all3 : List TV := [.t, .f, .u]
def ch : TV → String | .t => "T" | .f => "F" | .u => "U"

/-- 길이 n인 모든 배정을 T, F, U 순서의 사전식으로 -/
def assigns : Nat → List (List TV)
  | 0 => [[]]
  | n + 1 => all3.flatMap fun x => (assigns n).map (x :: ·)

def envOf (xs : Array TV) : Env := fun i => xs.getD i .u

def toCrits : List TV → Nat → Crits
  | [], _ => .nil
  | _ :: xs, i => .cons (.atom i) (toCrits xs (i + 1))

def main : IO Unit := do
  for a in all3 do IO.println s!"not {ch a} {ch a.neg}"
  for a in all3 do for b in all3 do
    IO.println s!"and {ch a}{ch b} {ch (a.and b)}"
    IO.println s!"or {ch a}{ch b} {ch (a.or b)}"
  for len in [0, 1, 2, 3, 4] do for n in [0, 1, 2, 3, 4, 5] do for xs in assigns len do
    let r := (Crit.atLeast n (toCrits xs 0)).eval (envOf xs.toArray)
    IO.println s!"atleast {n} {String.join (xs.map ch)} {ch r}"
  for (id, k, c) in library do
    let row := (assigns k).map fun xs => ch (c.eval (envOf xs.toArray))
    IO.println s!"criterion {id} {k} {String.join row}"
  for s in [Order.planned, .completed, .cancelled] do
    IO.println s!"accepts {(repr s).pretty.splitOn "." |>.getLast!} {s.acceptsResult}"
  let cs := [Clinical.confirmed, .suspected, .ruledOut, .resolved]
  for a in cs do for b in cs do
    IO.println s!"consistent {(repr a).pretty.splitOn "." |>.getLast!} {(repr b).pretty.splitOn "." |>.getLast!} {consistent [a, b]}"
