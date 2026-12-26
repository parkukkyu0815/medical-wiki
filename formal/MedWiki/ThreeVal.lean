/-!
# 3값 논리

`t` 참으로 확인됨, `f` 거짓으로 확인됨, `u` 측정하지 않음.
`src/medwiki/criteria.py`의 `k_not`, `k_and`, `k_or`, `k_at_least`와 같은 정의다.
-/
namespace MedWiki

inductive TV where
  | t | f | u
  deriving DecidableEq, Repr

namespace TV

def neg : TV → TV
  | t => f | f => t | u => u

def and : TV → TV → TV
  | f, _ => f
  | _, f => f
  | t, t => t
  | _, _ => u

def or : TV → TV → TV
  | t, _ => t
  | _, t => t
  | f, f => f
  | _, _ => u

/-- 참으로 확인된 수 `tc`와, 참일 수 있는 수(참 + 미측정) `pc`로 정하는 "n개 이상". -/
def ofCounts (n tc pc : Nat) : TV :=
  if n ≤ tc then t else if pc < n then f else u

/-- `a`에 정보가 더해져 `b`가 될 수 있다: 미측정이었거나 값이 그대로다. -/
def Refines (a b : TV) : Prop := a = u ∨ a = b

/-- 미측정은 음성이 아니다. -/
theorem unmeasured_ne_negative : u ≠ f := by decide

theorem neg_unmeasured : neg u = u := rfl

theorem refines_refl (a : TV) : Refines a a := Or.inr rfl

theorem neg_mono {a b : TV} (h : Refines a b) : Refines (neg a) (neg b) := by
  cases h with
  | inl h => subst h; exact Or.inl rfl
  | inr h => subst h; exact Or.inr rfl

theorem and_mono {a b c d : TV} (h₁ : Refines a b) (h₂ : Refines c d) :
    Refines (and a c) (and b d) := by
  unfold Refines at *
  cases a <;> cases b <;> cases c <;> cases d <;> simp_all [TV.and]

theorem or_mono {a b c d : TV} (h₁ : Refines a b) (h₂ : Refines c d) :
    Refines (or a c) (or b d) := by
  unfold Refines at *
  cases a <;> cases b <;> cases c <;> cases d <;> simp_all [TV.or]

theorem and_eq_t {a b : TV} : and a b = t ↔ a = t ∧ b = t := by
  cases a <;> cases b <;> simp [TV.and]

theorem or_eq_f {a b : TV} : or a b = f ↔ a = f ∧ b = f := by
  cases a <;> cases b <;> simp [TV.or]

end TV
end MedWiki
