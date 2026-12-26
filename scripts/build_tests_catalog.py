#!/usr/bin/env python3
"""검사 항목 표(src/medwiki/data/tests.json)를 만든다.

units: 표준 단위로 바꾸는 계수. 표준값 = 원값 * factor + offset
plaus: 사람에게서 관측 가능한 범위를 넉넉히 잡은 '입력 오류 탐지용' 한계. 정상 범위나 임상 기준이 아니다.
loinc: LOINC 2.83 부분집합(DisMech cache/loinc/terms.csv)에서 이름을 대조한 코드만 적는다. 없으면 비워 둔다.
"""
import json, pathlib
def T(key, ko, en, abbr, unit, units, lo, hi, syn=(), loinc=None, spec="blood", group="lab"):
    u = {unit: {"factor": "1"}}
    for k, v in units.items():
        u[k] = {"factor": v} if isinstance(v, str) else {"factor": v[0], "offset": v[1]}
    d = dict(key=key, ko=ko, en=en, abbr=abbr, unit=unit, units=u, plausible=[lo, hi], specimen=spec, group=group, synonyms=list(syn))
    if loinc: d["loinc"] = {"code": loinc[0], "display": loinc[1], "verified_by": "LOINC 2.83 subset (dismech@800e4a3f)"}
    return d
tests = [
 T("hemoglobin","혈색소","Hemoglobin","Hb","g/dL",{"g/L":"0.1"},"2","25",["헤모글로빈","HGB","혈색소량"],("718-7","Hemoglobin [Mass/volume] in Blood")),
 T("hematocrit","적혈구용적률","Hematocrit","Hct","%",{},"5","75",["헤마토크릿"]),
 T("wbc","백혈구수","White blood cell count","WBC","10*3/uL",{"10*9/L":"1","/uL":"0.001"},"0.1","500",["백혈구"]),
 T("platelet","혈소판수","Platelet count","PLT","10*3/uL",{"10*9/L":"1","/uL":"0.001"},"1","3000",["혈소판"]),
 T("ferritin","페리틴","Ferritin","","ng/mL",{"ug/L":"1"},"0.5","100000",["저장철","Ferritin"],("2276-4","Ferritin [Mass/volume] in Serum or Plasma")),
 T("glucose_fasting","공복혈당","Fasting glucose","FBS","mg/dL",{"mmol/L":"18.016"},"10","1500",["공복 혈당","FPG","식전혈당"]),
 T("glucose_random","임의혈당","Random glucose","","mg/dL",{"mmol/L":"18.016"},"10","2000",["수시혈당"]),
 T("hba1c","당화혈색소","Hemoglobin A1c","HbA1c","%",{"mmol/mol":["0.09148","2.152"]},"3","20",["당화헤모글로빈","A1C"],("4548-4","Hemoglobin A1c/Hemoglobin.total in Blood")),
 T("total_cholesterol","총콜레스테롤","Total cholesterol","TC","mg/dL",{"mmol/L":"38.67"},"30","1500",["콜레스테롤"]),
 T("ldl_cholesterol","LDL 콜레스테롤","LDL cholesterol","LDL-C","mg/dL",{"mmol/L":"38.67"},"5","1200",["LDL","저밀도지단백콜레스테롤"]),
 T("hdl_cholesterol","HDL 콜레스테롤","HDL cholesterol","HDL-C","mg/dL",{"mmol/L":"38.67"},"3","250",["HDL","고밀도지단백콜레스테롤"]),
 T("triglyceride","중성지방","Triglyceride","TG","mg/dL",{"mmol/L":"88.57"},"10","12000",["트리글리세라이드"]),
 T("creatinine","크레아티닌","Creatinine","Cr","mg/dL",{"umol/L":"0.011312"},"0.1","40",["혈청 크레아티닌","SCr"],("2160-0","Creatinine [Mass/volume] in Serum or Plasma")),
 T("egfr","추정사구체여과율","Estimated GFR","eGFR","mL/min/{1.73_m2}",{},"1","200",["사구체여과율","신사구체여과율"]),
 T("bun","혈액요소질소","Blood urea nitrogen","BUN","mg/dL",{"mmol/L":"2.801"},"1","300",["요소질소"]),
 T("uric_acid","요산","Uric acid","UA","mg/dL",{"umol/L":"0.016812"},"0.2","40",[]),
 T("sodium","나트륨","Sodium","Na","mmol/L",{"meq/L":"1"},"90","200",["소디움"],("2951-2","Sodium [Moles/volume] in Serum or Plasma")),
 T("potassium","칼륨","Potassium","K","mmol/L",{"meq/L":"1"},"1","12",["포타슘"],("2823-3","Potassium [Moles/volume] in Serum or Plasma")),
 T("calcium","칼슘","Calcium","Ca","mg/dL",{"mmol/L":"4.008"},"3","25",["총칼슘"]),
 T("ast","AST","Aspartate aminotransferase","AST","U/L",{},"1","30000",["SGOT","아스파르테이트아미노전이효소"]),
 T("alt","ALT","Alanine aminotransferase","ALT","U/L",{},"1","30000",["SGPT","알라닌아미노전이효소"],("1742-6","Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma")),
 T("ggt","감마지티피","Gamma-glutamyl transferase","GGT","U/L",{},"1","10000",["감마GTP","γ-GTP","r-GTP"]),
 T("total_bilirubin","총빌리루빈","Total bilirubin","","mg/dL",{"umol/L":"0.05847"},"0.05","80",["빌리루빈"]),
 T("albumin","알부민","Albumin","Alb","g/dL",{"g/L":"0.1"},"0.5","8",[]),
 T("crp","C-반응단백","C-reactive protein","CRP","mg/L",{"mg/dL":"10"},"0.01","700",["씨알피","C반응단백"],("1988-5","C reactive protein [Mass/volume] in Serum or Plasma")),
 T("hs_crp","고감도 C-반응단백","High-sensitivity CRP","hs-CRP","mg/L",{"mg/dL":"10"},"0.01","700",["고감도CRP"],("30522-7","C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method")),
 T("esr","적혈구침강속도","Erythrocyte sedimentation rate","ESR","mm/h",{"mm/hr":"1"},"0","200",[]),
 T("tsh","갑상선자극호르몬","Thyrotropin","TSH","uIU/mL",{"mIU/L":"1"},"0.001","1000",["갑상샘자극호르몬"],("3016-3","Thyrotropin [Units/volume] in Serum or Plasma")),
 T("free_t4","유리 티록신","Free thyroxine","fT4","ng/dL",{"pmol/L":"0.0777"},"0.05","15",["유리T4","Free T4"],("3024-7","Thyroxine (T4) free [Mass/volume] in Serum or Plasma")),
 T("vitamin_d","25-OH 비타민 D","25-hydroxyvitamin D","25(OH)D","ng/mL",{"nmol/L":"0.4006"},"1","300",["비타민D","비타민 D"]),
 T("d_dimer","D-이합체","D-dimer","","ug/mL{FEU}",{"mg/L{FEU}":"1","ng/mL{FEU}":"0.001"},"0.01","200",["디다이머","D-dimer"]),
 T("nt_probnp","NT-proBNP","N-terminal pro-BNP","NT-proBNP","pg/mL",{"ng/L":"1"},"1","200000",[]),
 T("urine_acr","요 알부민/크레아티닌비","Urine albumin-to-creatinine ratio","ACR","mg/g",{"mg/mmol":"8.840"},"0.1","30000",["UACR"],None,"urine"),
 T("sbp","수축기혈압","Systolic blood pressure","SBP","mm[Hg]",{},"40","300",["최고혈압","수축기 혈압"],("8480-6","Systolic blood pressure"),"none","vital"),
 T("dbp","이완기혈압","Diastolic blood pressure","DBP","mm[Hg]",{},"20","200",["최저혈압","이완기 혈압"],None,"none","vital"),
 T("heart_rate","심박수","Heart rate","HR","/min",{},"20","350",["맥박","맥박수"],None,"none","vital"),
 T("spo2","산소포화도","Oxygen saturation","SpO2","%",{},"30","100",[],None,"none","vital"),
 T("body_weight","체중","Body weight","","kg",{"[lb_av]":"0.45359237"},"1","400",["몸무게"],None,"none","vital"),
 T("bmi","체질량지수","Body mass index","BMI","kg/m2",{},"8","100",[],None,"none","vital"),
 T("waist","허리둘레","Waist circumference","","cm",{"[in_i]":"2.54"},"30","250",[],None,"none","vital"),
 T("body_temperature","체온","Body temperature","BT","Cel",{},"25","45",[],None,"none","vital"),
 T("ahi","무호흡저호흡지수","Apnea-hypopnea index","AHI","/h",{},"0","200",["수면무호흡지수"],None,"none","function"),
 T("lvef","좌심실박출률","Left ventricular ejection fraction","LVEF","%",{},"5","90",["박출률","심박출률"],None,"none","function"),
 T("reflux_time","정맥 역류 시간","Venous reflux time","","s",{"ms":"0.001"},"0","30",["역류시간"],None,"none","function"),
 T("abi","발목상완지수","Ankle-brachial index","ABI","1",{},"0.1","3",["발목상완혈압지수"],None,"none","function"),
 T("orthostatic_hr_increase","기립 시 심박수 증가","Orthostatic heart rate increase","","/min",{},"-50","150",["기립심박수증가"],None,"none","function"),
 T("orthostatic_sbp_drop","기립 시 수축기혈압 감소","Orthostatic systolic BP drop","","mm[Hg]",{},"-80","150",[],None,"none","function"),
 T("orthostatic_dbp_drop","기립 시 이완기혈압 감소","Orthostatic diastolic BP drop","","mm[Hg]",{},"-60","100",[],None,"none","function"),
]
p = pathlib.Path(__file__).resolve().parents[1] / "src/medwiki/data/tests.json"
p.write_text(json.dumps({"note": "plausible은 입력 오류 탐지용 한계이며 정상 범위가 아니다. LOINC 코드 고지는 DATA_LICENSES.md 참조.", "tests": tests}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(len(tests), "tests")
