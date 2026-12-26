# 어떤 Skill을 쓸까

사용자는 Skill 이름을 몰라도 된다. 말의 뜻으로 고르고, 겹치면 위에 있는 것을 먼저 한다.
개인 저장소에서는 `medwiki ask "<질문>"`이 의도와 추천 Skill을 함께 돌려준다.

| 사용자가 이렇게 말하면 | 먼저 쓸 Skill | 이어서 쓸 Skill |
|---|---|---|
| 지금 아프다, 갑자기, 쓰러졌다, 숨이 차다 | medical-safety-triage | symptom-tracking |
| 처음 시작할게, 뭐부터 하면 돼 | medical-onboarding | missing-information-detection |
| 결과지·PDF·사진을 올릴게, 추가할게 | medical-document-intake | medical-ocr-review, medical-data-extraction, medical-normalization |
| 이전 검사와 비교해 줘, 변화가 있어? | laboratory-analysis | medical-timeline, medical-knowledge-retrieval |
| 다른 병원 결과와 달라 | laboratory-analysis | medical-device-research, contradiction-detection |
| MRI·CT·초음파 판독지 | imaging-report-analysis | medical-knowledge-retrieval |
| 언제부터였지, 순서대로 정리해 줘 | medical-timeline | symptom-tracking |
| 어지러웠어, 통증이 있었어(기록) | symptom-tracking | medical-safety-triage |
| 약을 시작·중단했어, 약 정리 | medication-management | supplement-management |
| 영양제, 건강기능식품 | supplement-management | medication-management |
| 이 장비가 뭐야, 검사 원리 | medical-device-research | medical-knowledge-retrieval |
| 이 병이 뭐야, 수치가 무슨 뜻이야 | medical-knowledge-retrieval | evidence-evaluation |
| 논문·지침 찾아 줘 | medical-literature-research | evidence-evaluation |
| 원인이 뭘까, 연관이 있을까 | clinical-reasoning | differential-diagnosis-support, hypothesis-management |
| 이 가설 다시 봐 줘 | hypothesis-management | evidence-evaluation |
| 의사마다 말이 달라 | contradiction-detection | visit-preparation |
| 빠진 것, 확인할 것 정리 | missing-information-detection | contradiction-detection |
| 어느 과·어느 교수님 | doctor-matching-korea | hospital-research-korea, doctor-research-korea |
| 병원 정보 확인해 줘 | hospital-research-korea | doctor-research-korea |
| 내일 진료야, 한 장으로 만들어 줘 | visit-preparation | medical-report-generation |
| 진료 받고 왔어 | visit-follow-up | medication-management, retrospective-reassessment |
| 새 연구로 다시 검토해 줘 | knowledge-synchronization | retrospective-reassessment |
| 새 문헌 목록 처리(공용) | research-monitoring | evidence-evaluation, medical-wiki-maintenance |
| 지식 문서 고치기(공용) | medical-wiki-maintenance | evidence-evaluation |
| 기록이 맞는지 점검 | medical-record-audit | medical-verification |
| 요약해 줘, 그래프 | medical-report-generation | medical-timeline |
| 다른 AI에서 이어서 | cross-model-handoff | medical-verification |
| 개인정보가 걱정돼, 공개해도 돼? | privacy-and-security | medical-record-audit |

기록을 바꾼 뒤에는 항상 `medical-verification`으로 끝낸다.
