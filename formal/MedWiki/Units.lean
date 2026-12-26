/-!
# 단위 변환

검사 항목마다 등록된 단위끼리만 변환한다. 계수는 `분자/분모` 자연수로 나타낸다.
-/
namespace MedWiki

inductive Analyte where
  | crp | glucose | hemoglobin
  deriving DecidableEq, Repr

inductive Unit' where
  | mgL | mgdL | mmolL | gL | gdL
  deriving DecidableEq, Repr

/-- 표준 단위로 바꾸는 계수. 등록되지 않은 조합은 `none`. `tests.json`의 해당 항목과 같다. -/
def factor : Analyte → Unit' → Option (Nat × Nat)
  | .crp, .mgL => some (1, 1)
  | .crp, .mgdL => some (10, 1)
  | .glucose, .mgdL => some (1, 1)
  | .glucose, .mmolL => some (18016, 1000)
  | .hemoglobin, .gdL => some (1, 1)
  | .hemoglobin, .gL => some (1, 10)
  | _, _ => none

/-- 값 `n/d`를 `src`에서 `dst`로 바꾼다. 둘 중 하나라도 등록되지 않았으면 결과가 없다. -/
def convert (a : Analyte) (src dst : Unit') (v : Nat × Nat) : Option (Nat × Nat) :=
  match factor a src, factor a dst with
  | some (sn, sd), some (dn, dd) => some (v.1 * sn * dd, v.2 * sd * dn)
  | _, _ => none

theorem unregistered_source_rejected {a src dst v} (h : factor a src = none) :
    convert a src dst v = none := by simp [convert, h]

theorem unregistered_target_rejected {a src dst v} (h : factor a dst = none) :
    convert a src dst v = none := by
  unfold convert; rw [h]; split <;> simp_all

/-- 혈색소를 몰농도로 바꾸는 것처럼 등록되지 않은 변환은 어떤 값에서도 결과가 나오지 않는다. -/
theorem hemoglobin_mmol_rejected (v) (dst) : convert .hemoglobin .mmolL dst v = none :=
  unregistered_source_rejected rfl

/-- CRP에서 mg/dL을 mg/L로 바꾸면 정확히 10배다. 두 단위를 같다고 볼 수 없다. -/
theorem crp_mgdL_tenfold (n d : Nat) : convert .crp .mgdL .mgL (n, d) = some (n * 10, d) := by
  simp [convert, factor]

/-- 갔다가 돌아오면 같은 비율이다. -/
theorem convert_roundtrip {a src dst v w x} (h₁ : convert a src dst v = some w)
    (h₂ : convert a dst src w = some x) : x.1 * v.2 = v.1 * x.2 := by
  unfold convert at h₁ h₂
  split at h₁
  · rename_i sn sd dn dd hs hd
    rw [hs, hd] at h₂
    simp only [Option.some.injEq] at h₁ h₂
    subst h₁; subst h₂
    simp only
    simp only [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm]
  · cases h₁

end MedWiki
