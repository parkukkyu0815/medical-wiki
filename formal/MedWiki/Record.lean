/-!
# 기록에 대한 성질: 검사 일정, 질환 상태, 환자 구분, 추가 전용 원장
-/
namespace MedWiki

/-! ## 취소된 검사에서 결과가 생길 수 없다 -/

inductive Order where
  | planned | completed | cancelled
  deriving DecidableEq, Repr

/-- 허용되는 상태 변화. 취소된 일정은 되살리지 않고 새 일정을 만든다. -/
inductive Order.Step : Order → Order → Prop where
  | complete : Order.Step .planned .completed
  | cancel : Order.Step .planned .cancelled

inductive Order.Reach : Order → Order → Prop where
  | refl (s) : Order.Reach s s
  | step {a b c} : Order.Step a b → Order.Reach b c → Order.Reach a c

/-- 검사 결과를 연결할 수 있는지. `validate.relations`의 규칙과 같다. -/
def Order.acceptsResult : Order → Bool
  | .cancelled => false
  | _ => true

theorem cancelled_is_final {s : Order} (h : Order.Reach .cancelled s) : s = .cancelled := by
  cases h with
  | refl => rfl
  | step h _ => cases h

theorem no_result_from_cancelled {s : Order} (h : Order.Reach .cancelled s) :
    s ≠ .completed ∧ s.acceptsResult = false := by
  rw [cancelled_is_final h]; decide

/-! ## 배타적인 상태를 함께 확정할 수 없다 -/

inductive Clinical where
  | confirmed | suspected | ruledOut | resolved
  deriving DecidableEq, Repr

/-- 한 질환에 대해 함께 유효한 상태들의 검사. 확진과 배제가 함께 있으면 거부한다. -/
def consistent (xs : List Clinical) : Bool :=
  !(xs.contains .confirmed && xs.contains .ruledOut)

theorem consistent_exclusive {xs : List Clinical} (h : consistent xs = true) :
    ¬ (Clinical.confirmed ∈ xs ∧ Clinical.ruledOut ∈ xs) := by
  intro ⟨h₁, h₂⟩
  simp [consistent, h₁, h₂] at h

/-! ## 다른 환자의 자료가 들어올 수 없다 -/

structure Event where
  pid : String
  body : String
  deriving DecidableEq, Repr

/-- 환자 `p`의 원장. 모든 사건이 `p`의 것이라는 증거를 함께 가진다. -/
structure Ledger (p : String) where
  events : List Event
  owned : ∀ e ∈ events, e.pid = p

def Ledger.append {p : String} (l : Ledger p) (e : Event) : Option (Ledger p) :=
  if h : e.pid = p then
    some ⟨l.events ++ [e], by
      intro x hx
      rcases List.mem_append.mp hx with hx | hx
      · exact l.owned x hx
      · rw [List.mem_singleton.mp hx]; exact h⟩
  else none

theorem append_other_patient_rejected {p : String} (l : Ledger p) (e : Event) (h : e.pid ≠ p) :
    l.append e = none := by
  simp [Ledger.append, h]

theorem no_foreign_event {p q : String} (hpq : q ≠ p) (l : Ledger p) :
    ∀ e ∈ l.events, e.pid ≠ q := by
  intro e he hq
  exact hpq (hq ▸ l.owned e he)

/-- 추가 전용: 새 원장은 이전 원장을 그대로 앞부분으로 가진다. 정정도 추가이므로 이전 기록이 남는다. -/
theorem append_preserves_history {p : String} (l l' : Ledger p) (e : Event) (h : l.append e = some l') :
    l.events <+: l'.events := by
  unfold Ledger.append at h
  split at h
  · cases h; exact List.prefix_append _ _
  · cases h

end MedWiki
