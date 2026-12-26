"""합성 환자 세 명의 입력 묶음. 시험과 시나리오 실행이 함께 쓴다. 모두 지어낸 자료다."""
from pathlib import Path

HERE = Path(__file__).parent / "fixtures/patients"
OK = {"result": "matched", "basis": "합성 자료"}
GARAM, NURI, DASOM, LAON = "가람검진센터", "누리대학교병원", "다솜내과의원", "라온병원"


def doc(name, title, inst, date, ref="@1"):
    return {"ref": ref, "file": str(HERE / name), "title": title, "institution": inst, "document_date": date, "patient_check": OK}


def talk(text, title="대화", ref="@1", date=None):
    return {"ref": ref, "kind": "conversation", "title": title, "text": text, "patient_check": OK} | ({"document_date": date} if date else {})


def ev(type_, title, assertion, dates, data, quote=None, src="@1", page=None, **kw):
    s = {"id": src} | ({"quote": quote} if quote else {}) | ({"page": page} if page else {})
    return {"type": type_, "title": title, "assertion": assertion, "dates": dates, "source": s, "data": data} | kw


def lab(name, value, unit, quote, date, inst, low=None, high=None, flag=None, src="@1", kind="collected", **data):
    d = {"name": name, "value": value, "unit": unit} | data
    if low or high:
        d["ref"] = {k: v for k, v in (("low", low), ("high", high)) if v}
    if flag:
        d["flag"] = flag
    return ev("test_result", name, "device_measurement", {kind: date}, d, quote, src, 1, institution=inst)


P01_BASIC = {
    "sources": [talk("저는 1975년생 남자예요. 약물 알레르기는 없어요. 먹는 약도 없습니다. 아버지가 당뇨병이 있으세요.", "처음 대화", date="2025-03-01")],
    "events": [
        ev("profile", "기본 정보", "patient_experience", {"unknown": True}, {"birth_year": 1975, "sex": "male"}, "1975년생 남자"),
        ev("allergy", "약물 알레르기 없음", "patient_experience", {"unknown": True}, {"substance": "약물", "status": "absent"}, "약물 알레르기는 없어요"),
        ev("family_history", "아버지 당뇨병", "patient_experience", {"unknown": True}, {"relation": "아버지", "condition": "당뇨병"}, "아버지가 당뇨병이 있으세요"),
    ],
}

# extract가 만든 초안에 사람이 날짜와 조건을 채운 것과 같은 결과를 시험에서 직접 쓴다.
P01_CLINIC = {
    "sources": [doc("p01-clinic-2026.txt", "2026년 4월 다솜내과의원 결과지", DASOM, "2026-04-16")],
    "events": [
        lab("포도당(공복)", "6.4", "mmol/L", "포도당(공복)          6.4  H    mmol/L      3.9-5.5", "2026-04-16", DASOM, "3.9", "5.5", "H", test_key="glucose_fasting", fasting="no"),
        lab("LDL-C", "3.6", "mmol/L", "LDL-C                 3.6  H    mmol/L      0-3.4", "2026-04-16", DASOM, "0", "3.4", "H", fasting="no"),
        lab("CRP", "0.31", "mg/dL", "CRP                   0.31      mg/dL       0-0.5", "2026-04-16", DASOM, "0", "0.5"),
        lab("크레아티닌", "84", "umol/L", "크레아티닌            84        umol/L      62-106", "2026-04-16", DASOM, "62", "106"),
    ],
}

_P02_TALK = ("저는 1988년생 여자고 페니실린 먹고 두드러기가 난 적이 있어요. 2025년 가을부터 일어설 때 어지러워요. "
             "5월 20일 아침에 일어나다가 눈앞이 캄캄해져서 1분쯤 벽을 잡고 있었어요. 6월 3일에도 샤워하고 나서 어지럽고 심장이 빨리 뛰었어요. "
             "철분약은 2026년 2월 20일부터 먹다가 속이 쓰려서 4월 1일에 끊었고 5월 10일에 다시 먹기 시작했어요. "
             "5월 2일에 하기로 했던 24시간 심전도는 제가 취소했어요. 6월 30일에 다시 예약했어요.")
P02_BASIC = {
    "sources": [talk(_P02_TALK, "2026-06-05 대화", date="2026-06-05")],
    "events": [
        ev("profile", "기본 정보", "patient_experience", {"unknown": True}, {"birth_year": 1988, "sex": "female"}, "1988년생 여자"),
        ev("allergy", "페니실린 두드러기", "patient_experience", {"unknown": True, "as_stated": "난 적이 있어요"}, {"substance": "페니실린", "status": "present", "reaction": "두드러기"}, "페니실린 먹고 두드러기가 난 적이 있어요"),
        ev("symptom", "일어설 때 어지럼", "patient_experience", {"onset": "2025", "as_stated": "2025년 가을부터"}, {"name": "기립 시 어지럼", "status": "present", "triggers": "일어설 때"}, "2025년 가을부터 일어설 때 어지러워요"),
        ev("symptom_episode", "아침 기상 시 눈앞이 캄캄함", "patient_experience", {"occurred": "2026-05-20"}, {"name": "기립 시 어지럼", "duration": "1분쯤", "triggers": "아침에 일어나다가", "associated": ["눈앞이 캄캄해짐"]}, "5월 20일 아침에 일어나다가 눈앞이 캄캄해져서 1분쯤 벽을 잡고 있었어요"),
        ev("symptom_episode", "샤워 뒤 어지럼과 빠른 심장박동", "patient_experience", {"occurred": "2026-06-03"}, {"name": "기립 시 어지럼", "triggers": "샤워하고 나서", "associated": ["심장이 빨리 뜀"]}, "6월 3일에도 샤워하고 나서 어지럽고 심장이 빨리 뛰었어요"),
        ev("medication", "철분약 시작", "patient_experience", {"occurred": "2026-02-20"}, {"name": "철분약", "action": "start"}, "철분약은 2026년 2월 20일부터 먹다가"),
        ev("medication", "철분약 중단", "patient_experience", {"occurred": "2026-04-01"}, {"name": "철분약", "action": "stop", "reason": "속쓰림"}, "속이 쓰려서 4월 1일에 끊었고"),
        ev("medication", "철분약 재개", "patient_experience", {"occurred": "2026-05-10"}, {"name": "철분약", "action": "resume"}, "5월 10일에 다시 먹기 시작했어요"),
        ev("test_order", "24시간 심전도 취소", "patient_experience", {"scheduled": "2026-05-02"}, {"name": "24시간 심전도", "status": "cancelled", "reason": "본인이 취소"}, "5월 2일에 하기로 했던 24시간 심전도는 제가 취소했어요"),
        ev("test_order", "24시간 심전도 재예약", "patient_experience", {"scheduled": "2026-06-30"}, {"name": "24시간 심전도", "status": "planned"}, "6월 30일에 다시 예약했어요"),
        ev("open_issue", "어지럼 원인", "patient_experience", {"unknown": True}, {"question": "일어설 때 어지러운 이유가 무엇인지", "status": "open"}, "일어설 때 어지러워요"),
    ],
}
_DEV = {"status": "uncertain", "model": "TILT-3", "note": "뒤 글자 판독 불가"}
P02_TILT = {
    "sources": [doc("p02-tilt.txt", "2026년 2월 자율신경 기능검사 결과", NURI, "2026-02-12")],
    "events": [
        lab("누운 자세 심박수", "68", "bpm", "누운 자세 심박수        68        bpm", "2026-02-10", NURI, kind="performed", test_key="heart_rate", posture="누운 자세", device=_DEV),
        lab("기립 10분 심박수", "104", "bpm", "기립 10분 심박수        104       bpm", "2026-02-10", NURI, kind="performed", test_key="heart_rate", posture="기립 10분", device=_DEV),
        lab("누운 자세 수축기혈압", "112", "mmHg", "누운 자세 수축기혈압    112       mmHg", "2026-02-10", NURI, kind="performed", test_key="sbp", posture="누운 자세", device=_DEV),
        lab("기립 3분 수축기혈압", "108", "mmHg", "기립 3분 수축기혈압     108       mmHg", "2026-02-10", NURI, kind="performed", test_key="sbp", posture="기립 3분", device=_DEV),
        ev("clinician_statement", "기립 검사 소견", "clinician_record", {"performed": "2026-02-10", "reported": "2026-02-12"}, {"statement": "기립 후 심박수 증가. 임상 양상과 함께 판단 요함."}, "소견: 기립 후 심박수 증가. 임상 양상과 함께 판단 요함.", institution=NURI),
    ],
}
P02_BLOOD = {
    "sources": [doc("p02-blood.txt", "2026년 2월 혈액검사 결과지", NURI, "2026-02-10")],
    "events": [
        lab("혈색소", "11.6", "g/dL", "혈색소                11.6  L   g/dL        12.0-16.0", "2026-02-10", NURI, "12.0", "16.0", "L"),
        lab("페리틴", "9.0", "ng/mL", "페리틴                9.0  L    ng/mL       11-307", "2026-02-10", NURI, "11", "307", "L"),
        lab("TSH", "2.10", "uIU/mL", "TSH                   2.10      uIU/mL      0.4-4.5", "2026-02-10", NURI, "0.4", "4.5"),
    ],
}
P03 = {
    "sources": [
        talk("저는 1959년생 여자예요. 설파제 알레르기가 있어요. 고혈압은 2015년에 진단받았어요. 라온병원에서는 허리 디스크 수술을 권하셨어요. 2026년 1월 22일이었어요. 어떤 분은 수술하지 말라고 하셔서 헷갈려요.", "2026-02-05 대화", "@1", "2026-02-05"),
        doc("p03-mri.txt", "2026년 1월 요추 MRI 판독지", LAON, "2026-01-21", "@2"),
        doc("p03-opinions.txt", "2026년 2월 재활의학과 외래 기록", NURI, "2026-02-03", "@3"),
    ],
    "events": [
        ev("profile", "기본 정보", "patient_experience", {"unknown": True}, {"birth_year": 1959, "sex": "female"}, "1959년생 여자"),
        ev("allergy", "설파제 알레르기", "patient_experience", {"unknown": True}, {"substance": "설파제", "status": "present"}, "설파제 알레르기가 있어요"),
        ev("condition", "고혈압", "patient_recall_of_clinician", {"onset": "2015"}, {"name": "고혈압", "clinical_status": "confirmed"}, "고혈압은 2015년에 진단받았어요"),
        ev("clinician_statement", "수술 권유(기억)", "patient_recall_of_clinician", {"visit": "2026-01-22"}, {"statement": "허리 디스크 수술을 권함", "topic": "허리 수술", "stance": "supports"}, "허리 디스크 수술을 권하셨어요", institution=LAON),
        ev("imaging_report", "요추 MRI", "report_reading", {"performed": "2026-01-20", "reported": "2026-01-21"}, {"name": "요추 MRI", "modality": "MRI", "body_part": "요추", "posture": "누운 자세", "findings": "L4-5 추간판의 경미한 팽윤. 척추관 협착 없음.", "impression": "L4-5 경미한 추간판 팽윤. 임상 소견과 대조 바람."}, "결론: L4-5 경미한 추간판 팽윤. 임상 소견과 대조 바람.", "@2", 1, institution=LAON),
        ev("clinician_statement", "보존적 치료 권고", "clinician_record", {"visit": "2026-02-03"}, {"statement": "보존적 치료를 우선 권고. 수술은 현재 필요하지 않음.", "department": "재활의학과", "topic": "허리 수술", "stance": "opposes"}, "허리 통증은 보존적 치료를 우선 권고함. 수술은 현재 필요하지 않음.", "@3", 1, institution=NURI),
        ev("condition", "추간판탈출증 의심", "patient_recall_of_clinician", {"visit": "2026-01-22"}, {"name": "추간판탈출증", "clinical_status": "suspected"}, "허리 디스크 수술을 권하셨어요", institution=LAON),
    ],
}
