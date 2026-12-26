# 구현·시험 결과 보고서

기준일 2026-12-26. 실제로 실행한 것만 적었다. 실행하지 못한 것은 [검증하지 못한 것](#검증하지-못한-것)에 있다.

## 한눈에 보기

| 검사 | 결과 |
|---|---|
| 전체 시험(pytest) | 272건 통과, 실패 0, 건너뜀 0 (Lean 설치 환경). Lean이 없으면 진리표 시험 1건은 건너뛴다 |
| 커버리지(줄+분기) | `src/medwiki` 87% |
| 시나리오 1~8 | 확인 항목 41개 통과, 실패 0 ([자세히](SCENARIO_RESULTS.md)) |
| Lean 4 v4.15.0 | `lake build` 성공. `sorry`와 임의 공리 없음 |
| Lean과 Python 진리표 | 771줄 모두 일치 |
| Z3 | 진단 기준 5개의 성질 20건 증명 |
| 인용문 대조 | 근거로 쓴 문장 211건이 원문에 글자 그대로 있음. 그중 182건은 PubMed 초록과 다시 대조했고, 29건은 본문 문장이라 초록으로는 다시 대조하지 못함 |
| 인용 논문 186편의 철회 확인 | 철회 0편, 정정 공고 10건(논문 8편) |
| 전체 Git 이력의 민감정보 검사 | 발견 0건 |

커버리지가 낮은 곳: `handoff.py` 75%, `compare.py` 76%, `textsource.py` 78%, `cli.py` 81%. 대부분 오류 안내와 드문 입력을 다루는 갈래다.

## 실제 원격 동기화

모의 서버가 아니라 GitHub에 올린 이 저장소에서 읽어 확인했다. 환자는 합성이다.

| 단계 | 결과 |
|---|---|
| `new_personal_repo.py`로 새 저장소 만들기 | 파일 89개 |
| 결과지 PDF 두 장(2025년, 2026년) 추출과 입력 | 각 11항목, 원문 대조 PASS |
| `knowledge sync` | GitHub에서 관련 문서 16건을 받음. 다시 실행하면 바뀐 것 0건 |
| `validate` | 일부러 10배로 만든 CRP 1건을 사람 확인 필요로 표시 |
| `report` | A4 PDF 1쪽 |
| `match` | 공식 페이지를 연 의료진만 추천 |

읽으려는 가지에 `dist/`가 없을 때 오류로 멈추지 않고 최신인지 모른다고 알리는 것도 실제 원격에서 확인했다.

## 필수 시험 항목과 시험의 대응

파일을 적지 않은 것은 `tests/test_cases.py`에 있다.

| 항목 | 시험 |
|---|---|
| 정상 결과 입력 | `test_01_normal_input` |
| 여러 병원, 다른 날짜, 단위 변경 | `test_02_hospitals_dates_units` |
| 같은 검사 중복 | `test_03_duplicates` |
| OCR 오류 | `test_06_ocr_text_is_never_pass`, `test_06_real_ocr_image` |
| 소수점 오류, 12.0→120 | `test_08_*` 세 건 |
| mg/L→mg/dL | `test_09_wrong_unit_is_blocked` |
| 날짜 오류, 2월 30일 | `test_10_*` 세 건 |
| 다른 환자 혼입 | `test_12_*` 두 건 |
| 출처 누락, 없는 출처 | `test_13_missing_source` |
| AI 추론이 사실로 저장 | `test_15_*` 두 건 |
| 계획과 실시 구분 | `test_16_planned_is_not_done` |
| 취소된 검사 | `test_17_result_on_cancelled_order_is_blocked` |
| 불확실한 장비 모델 | `test_18_uncertain_device` |
| 상충하는 소견 | `test_19_conflicting_opinions` |
| 약 중단·재개 | `test_20_*` 두 건 |
| 알레르기 | `test_21_allergy_overlap` |
| 기록 정정 | `tests/test_store.py`의 `test_correction_*`, `test_double_correction_is_refused` |
| 이전 버전 변경안 | `test_23_*` 세 건 |
| 공용 저장소 접근 실패 | `tests/test_knowledge.py`의 `test_24_*` 두 건 |
| 공용 지식 업데이트 | 같은 파일 `test_25_update_flags_old_analysis` |
| 최신 문헌에 의한 재검토 | 같은 파일 `test_hypothesis_history_and_recheck`, `tests/test_tools.py`의 `test_collect_is_incremental_and_deduplicated` |
| 철회 논문 | `tests/test_knowledge.py`의 `test_27_retracted_paper`, `tests/test_tools.py`의 `test_retraction_and_erratum` |
| 의료진 소속 변경 | `tests/test_registry.py`의 `test_recheck_keeps_ids_and_never_deletes` |
| 논문 저자와 진료 분야 불일치 | `tests/test_tools.py`의 `test_match_uses_official_focus_only` |
| Prompt Injection | `test_31_*` 세 건, `tests/test_knowledge.py`의 `test_injected_document_is_quarantined` |
| 민감정보 공개 유입 방지 | `test_32_*` 두 건, `tests/test_tools.py`의 `test_history_scan_finds_deleted_secret`, `test_private_terms_and_commit_message` |
| 반복 실행 일관성 | `test_33_same_input_same_output` |
| 모델이 바뀐 뒤 이어받기 | `test_34_handoff_and_resume` |
| 원본 수치와 구조화 수치 대조 | `test_08_*`, `test_status_*` 네 건 |
| 다섯 상태의 구분 | `test_every_status_can_occur` |

## 자체 코드 리뷰에서 찾아 고친 것

11건이다. 되살아나지 않게 `tests/test_review_fixes.py`에 시험을 두었다. 중요한 것만 적는다.

- 결과지를 등록할 때 출처 이름을 검사하기 전에 파일을 복사해 정해진 폴더 밖에 쓸 수 있었다.
- 받아 둔 지식 문서를 쓸 때 해시를 다시 확인하지 않는 곳이 있었다.
- 숫자로 시작하는 검사명과 "음성/양성" 결과를 추출에서 조용히 빠뜨렸다. 지금은 직접 옮겨야 할 줄로 알린다.
- 문헌이 500건을 넘으면 수집이 계속 실패했다. 지금은 기간을 나눠 가져온다.
- Apple Health의 묶음 기록을 두 번 셌다.

## 검증하지 못한 것

| 항목 | 이유 |
|---|---|
| ChatGPT, Gemini에서 실제로 쓰기 | 이 환경에서 실행할 수 없다. 변경안 파일을 흉내 내어 절차만 확인했다 |
| AI가 쓰는 설명 문장의 질 | 프로그램이 하는 일만 시험했다. Skill을 따르는 정도는 AI마다 다를 수 있다 |
| 의학 내용의 임상적 타당성 | 의료진이 검토한 문서가 0건이다 |
| 정해진 시각의 문헌 수집 | 기본 브랜치에 합친 뒤 GitHub Actions에서 한 번 성공했지만, 예약 시각에 도는 것은 아직 보지 못했다 |
| 정정 공고 10건의 내용 | 공고의 제목만 보인다. 우리가 쓴 초록 문장이 영향을 받는지는 확인하지 못했다 |
| 실제 병원 결과지의 다양한 양식 | 합성 결과지로만 시험했다. 양식이 다르면 자동 추출이 줄을 놓칠 수 있다 |
| 손글씨, 흐린 사진 | 인쇄체를 그린 그림 한 장으로만 시험했다 |

## 다시 실행하는 방법

```bash
python3 -m pytest -n auto --cov=src/medwiki --cov-branch
```

```bash
python3 scripts/run_scenarios.py
```

```bash
cd formal && lake build && lake exe truthtable | diff - truth_table.txt
```

같은 검사를 GitHub의 Actions 탭에 있는 CI가 푸시마다 한다(Python 3.11과 3.13).
