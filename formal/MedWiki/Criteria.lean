import MedWiki.ThreeVal
/-!
# 진단 기준 조건식

`criteria.py`의 `evaluate`와 같은 모양의 조건식과 그 평가. 여기서 증명하는 것은 *규칙을 적용하는 논리*이며,
기준 자체가 의학적으로 옳은지는 증명하지 않는다.
-/
namespace MedWiki
open TV

mutual
inductive Crit where
  | atom (i : Nat)
  | neg (c : Crit)
  | all (cs : Crits)
  | any (cs : Crits)
  | atLeast (n : Nat) (cs : Crits)
inductive Crits where
  | nil
  | cons (c : Crit) (cs : Crits)
end

abbrev Env := Nat → TV

mutual
def Crit.eval (e : Env) : Crit → TV
  | .atom i => e i
  | .neg c => TV.neg (c.eval e)
  | .all cs => cs.evalAll e
  | .any cs => cs.evalAny e
  | .atLeast n cs => TV.ofCounts n (cs.countT e) (cs.countP e)
def Crits.evalAll (e : Env) : Crits → TV
  | .nil => t
  | .cons c cs => TV.and (c.eval e) (cs.evalAll e)
def Crits.evalAny (e : Env) : Crits → TV
  | .nil => f
  | .cons c cs => TV.or (c.eval e) (cs.evalAny e)
/-- 참으로 확인된 조건의 수 -/
def Crits.countT (e : Env) : Crits → Nat
  | .nil => 0
  | .cons c cs => (if c.eval e = t then 1 else 0) + cs.countT e
/-- 참일 가능성이 남은 조건의 수 (거짓으로 확인되지 않은 것) -/
def Crits.countP (e : Env) : Crits → Nat
  | .nil => 0
  | .cons c cs => (if c.eval e = f then 0 else 1) + cs.countP e
end

/-- 검사가 더해진 환경: 이미 측정한 값은 바뀌지 않고, 미측정이던 것만 채워질 수 있다. -/
def EnvRefines (e₁ e₂ : Env) : Prop := ∀ i, TV.Refines (e₁ i) (e₂ i)

mutual
/-- **핵심 정리.** 이미 나온 참·거짓은 검사를 더 해도 뒤집히지 않는다.
따라서 미측정 항목이 결과를 바꿀 수 있다면 평가는 반드시 `u`(판정 불가)다. -/
theorem Crit.eval_mono {e₁ e₂ : Env} (h : EnvRefines e₁ e₂) :
    ∀ c : Crit, TV.Refines (c.eval e₁) (c.eval e₂)
  | .atom i => by simpa [Crit.eval] using h i
  | .neg c => by simpa [Crit.eval] using TV.neg_mono (Crit.eval_mono h c)
  | .all cs => by simpa [Crit.eval] using Crits.evalAll_mono h cs
  | .any cs => by simpa [Crit.eval] using Crits.evalAny_mono h cs
  | .atLeast n cs => by
      have h₁ := Crits.countT_le h cs
      have h₂ := Crits.countP_le h cs
      unfold TV.Refines
      simp only [Crit.eval, TV.ofCounts]
      split
      · right; rw [if_pos (Nat.le_trans ‹_› h₁)]
      · split
        · have h₃ := Crits.countT_le_countP e₂ cs
          right
          rw [if_neg (by omega), if_pos (by omega)]
        · left; rfl
theorem Crits.evalAll_mono {e₁ e₂ : Env} (h : EnvRefines e₁ e₂) :
    ∀ cs : Crits, TV.Refines (cs.evalAll e₁) (cs.evalAll e₂)
  | .nil => by simpa [Crits.evalAll] using TV.refines_refl t
  | .cons c cs => by
      simpa [Crits.evalAll] using TV.and_mono (Crit.eval_mono h c) (Crits.evalAll_mono h cs)
theorem Crits.evalAny_mono {e₁ e₂ : Env} (h : EnvRefines e₁ e₂) :
    ∀ cs : Crits, TV.Refines (cs.evalAny e₁) (cs.evalAny e₂)
  | .nil => by simpa [Crits.evalAny] using TV.refines_refl f
  | .cons c cs => by
      simpa [Crits.evalAny] using TV.or_mono (Crit.eval_mono h c) (Crits.evalAny_mono h cs)
theorem Crits.countT_le {e₁ e₂ : Env} (h : EnvRefines e₁ e₂) :
    ∀ cs : Crits, cs.countT e₁ ≤ cs.countT e₂
  | .nil => by simp [Crits.countT]
  | .cons c cs => by
      have h₁ := Crit.eval_mono h c
      have h₂ := Crits.countT_le h cs
      simp only [Crits.countT]
      cases h₁ with
      | inl hu => rw [hu]; simp; omega
      | inr he => rw [he]; omega
theorem Crits.countP_le {e₁ e₂ : Env} (h : EnvRefines e₁ e₂) :
    ∀ cs : Crits, cs.countP e₂ ≤ cs.countP e₁
  | .nil => by simp [Crits.countP]
  | .cons c cs => by
      have h₁ := Crit.eval_mono h c
      have h₂ := Crits.countP_le h cs
      simp only [Crits.countP]
      cases h₁ with
      | inl hu => rw [hu]; simp; split <;> omega
      | inr he => rw [he]; omega
theorem Crits.countT_le_countP (e : Env) : ∀ cs : Crits, cs.countT e ≤ cs.countP e
  | .nil => by simp [Crits.countT, Crits.countP]
  | .cons c cs => by
      have h := Crits.countT_le_countP e cs
      simp only [Crits.countT, Crits.countP]
      cases c.eval e <;> simp <;> omega
end

inductive Crits.Mem : Crit → Crits → Prop where
  | head (c cs) : Crits.Mem c (.cons c cs)
  | tail {c} (d) {cs} : Crits.Mem c cs → Crits.Mem c (.cons d cs)

/-- 필수 조건 가운데 하나라도 확인되지 않았으면(거짓이든 미측정이든) 기준 충족이 될 수 없다. -/
theorem missing_required_not_met {e : Env} {c : Crit} {cs : Crits}
    (hm : Crits.Mem c cs) (hc : c.eval e ≠ t) : (Crit.all cs).eval e ≠ t := by
  simp only [Crit.eval]
  induction hm with
  | head cs => intro h; simp only [Crits.evalAll] at h; exact hc (TV.and_eq_t.mp h).1
  | tail d _ ih => intro h; simp only [Crits.evalAll] at h; exact ih (TV.and_eq_t.mp h).2

/-- "n개 이상"은 실제로 확인된 조건이 n개 이상일 때만 충족된다. 미측정은 세지 않는다. -/
theorem atLeast_met_iff {e : Env} {n : Nat} {cs : Crits} :
    (Crit.atLeast n cs).eval e = t ↔ n ≤ cs.countT e := by
  simp only [Crit.eval, TV.ofCounts]
  constructor
  · intro h
    split at h
    · assumption
    · split at h <;> cases h
  · intro h; rw [if_pos h]

/-- "n개 이상"이 거짓이 되려면 미측정을 모두 참으로 쳐도 n개에 못 미쳐야 한다. -/
theorem atLeast_unmet_imp {e : Env} {n : Nat} {cs : Crits}
    (h : (Crit.atLeast n cs).eval e = f) : cs.countP e < n := by
  simp only [Crit.eval, TV.ofCounts] at h
  split at h
  · cases h
  · split at h
    · assumption
    · cases h

/-- 같은 기록에 대해 충족과 불충족이 함께 나올 수 없다. -/
theorem met_unmet_exclusive (e : Env) (c : Crit) : ¬ (c.eval e = t ∧ c.eval e = f) := by
  intro ⟨h₁, h₂⟩
  rw [h₁] at h₂
  cases h₂

end MedWiki
