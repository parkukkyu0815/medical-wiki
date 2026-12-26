import MedWiki.Criteria
/-! 자동 생성: scripts/gen_lean_criteria.py. 직접 고치지 말 것. -/
namespace MedWiki

/-- 당뇨병 진단 기준(ADA 2025). 조건 순서: hba1c>=6.5% / glucose_fasting>=126mg/dL / ogtt_2h_ge_200 / same_test_repeated_abnormal / glucose_random>=200mg/dL / classic_hyperglycemia_symptoms -/
def c_diabetes_ada_2025 : Crit := (.any (.cons (.atLeast 2 (.cons (.atom 0) (.cons (.atom 1) (.cons (.atom 2) (.cons (.atom 3) .nil))))) (.cons (.all (.cons (.atom 4) (.cons (.atom 5) .nil))) .nil)))

/-- 아무것도 측정하지 않으면 판정할 수 없다. -/
theorem c_diabetes_ada_2025_unmeasured : c_diabetes_ada_2025.eval (fun _ => .u) = .u := by rfl

/-- 체위기립빈맥증후군(POTS) 특징(HRS 2015, 성인). 조건 순서: frequent_orthostatic_symptoms / orthostatic_hr_increase>=30/min / orthostatic_sbp_drop>20mm[Hg] -/
def c_pots_hrs_2015 : Crit := (.all (.cons (.atom 0) (.cons (.atom 1) (.cons (.neg (.atom 2)) .nil))))

/-- 아무것도 측정하지 않으면 판정할 수 없다. -/
theorem c_pots_hrs_2015_unmeasured : c_pots_hrs_2015.eval (fun _ => .u) = .u := by rfl

/-- 기립성 저혈압 정의. 조건 순서: orthostatic_sbp_drop>=20mm[Hg] / orthostatic_dbp_drop>=10mm[Hg] -/
def c_orthostatic_hypotension : Crit := (.any (.cons (.atom 0) (.cons (.atom 1) .nil)))

/-- 아무것도 측정하지 않으면 판정할 수 없다. -/
theorem c_orthostatic_hypotension_unmeasured : c_orthostatic_hypotension.eval (fun _ => .u) = .u := by rfl

/-- 대사증후군 구성 요소(5개 중 3개). 조건 순서: waist_above_regional_cutoff / triglyceride>=150mg/dL / female / hdl_cholesterol<50mg/dL / male / hdl_cholesterol<40mg/dL / sbp>=130mm[Hg] / dbp>=85mm[Hg] / glucose_fasting>=100mg/dL -/
def c_metabolic_syndrome : Crit := (.atLeast 3 (.cons (.atom 0) (.cons (.atom 1) (.cons (.any (.cons (.all (.cons (.atom 2) (.cons (.atom 3) .nil))) (.cons (.all (.cons (.atom 4) (.cons (.atom 5) .nil))) .nil))) (.cons (.any (.cons (.atom 6) (.cons (.atom 7) .nil))) (.cons (.atom 8) .nil))))))

/-- 아무것도 측정하지 않으면 판정할 수 없다. -/
theorem c_metabolic_syndrome_unmeasured : c_metabolic_syndrome.eval (fun _ => .u) = .u := by rfl

/-- 하지불안증후군의 핵심 특징. 조건 순서: urge_to_move / worse_at_rest / evening_or_night / relieved_by_movement -/
def c_restless_legs_core : Crit := (.all (.cons (.atom 0) (.cons (.atom 1) (.cons (.atom 2) (.cons (.atom 3) .nil)))))

/-- 아무것도 측정하지 않으면 판정할 수 없다. -/
theorem c_restless_legs_core_unmeasured : c_restless_legs_core.eval (fun _ => .u) = .u := by rfl

def library : List (String × Nat × Crit) := [("diabetes-ada-2025", 6, c_diabetes_ada_2025), ("pots-hrs-2015", 3, c_pots_hrs_2015), ("orthostatic-hypotension", 2, c_orthostatic_hypotension), ("metabolic-syndrome", 9, c_metabolic_syndrome), ("restless-legs-core", 4, c_restless_legs_core)]

end MedWiki
