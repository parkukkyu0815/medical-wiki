# 현재 상태

기준일 2026-12-26. 숫자는 `dist/index.json`과 [시험 보고서](docs/TEST_REPORT.md)에서 옮겼다.

## 구현되어 시험을 통과한 것

| 기능 | 위치 |
|---|---|
| 추가 전용 기록 원장, 정정 이력 | `src/medwiki/store.py` |
| 결과지 PDF·사진·글에서 추출 | `intake.py`, `textsource.py` |
| 13계층 검증과 다섯 상태 | `validate.py` |
| 단위 변환과 비교 가능성 판단(검사 48종) | `units.py`, `compare.py` |
| 3값 논리 진단 기준 5개, Lean 4와 Z3 증명 | `criteria.py`, `smt.py`, `formal/` |
| 가설 관리와 새 정보에 따른 재검토 | `hypothesis.py` |
| 공용 지식 동기화와 격리 | `knowledge.py` |
| 진료과·병원·의료진 찾기 | `match.py` |
| 장비 조회 | `knowledge.py`의 `find_device` |
| A4 한 장 진료 자료, 시간순 정리, 그래프 | `reports.py`, `wiki.py` |
| 다른 AI에 넘기고 변경안 받기 | `handoff.py` |
| 응급 표현 확인 | `triage.py` |
| 개인정보와 숨은 명령 검사 | `privacy.py` |
| 문헌 수집, 철회·정정 확인 | `literature.py` |
| Apple Health 가져오기 | `wearable.py` |
| Skill 35종 | `skills/` |
| 개인 저장소 생성과 갱신 | `scripts/new_personal_repo.py` |

## 채워진 자료의 양

| 자료 | 양 | 주의 |
|---|---|---|
| 지식 문서 | 59건 (질환 33, 검사 12, 장비 5, 증상 4, 기초 3, 개념 2) | 의료진 검토 0건, 초안 1건 |
| 주장 | 390개, 원문 문장 확인 211개 | 나머지 179개는 미확인으로 표시 |
| 분류 체계 | 36개 분야 가운데 20개는 문서가 없음 | [TAXONOMY](knowledge/TAXONOMY.md) |
| 병원 | 17곳, 공식 확인 15곳 | 서울대병원과 경희대병원은 확인 필요 |
| 의료진 | 1,031명, 공식 확인 1,020명 | 병원의 일부 진료과만. 전국 목록이 아님 |
| 장비 | 6종, 제조사 설명서 확인 3종 | 나머지 3종은 확인 필요 |
| 문헌 대기 목록 | 403건 | 읽지 않은 서지 정보 |

만든 것은 넓혀 갈 수 있는 체계와 우선 분야의 일부 지식이다. 의학 전체를 담지 않았다.

## 구현하지 않은 것

FHIR 내보내기, DICOM 영상 읽기, 뜻으로 찾는 검색(임베딩), Europe PMC·Crossref 자동 연결. 이유는 [선행 조사](docs/RESEARCH.md)와 [ROADMAP](ROADMAP.md)에 있다.
