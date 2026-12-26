# 병원·의료진·장비 등록 방법

## 두 가지 상태

| `verification.status` | `method` | 쓰임 |
|---|---|---|
| `verified` | `official_page_opened` 공식 페이지를 직접 열어 읽음 | 추천에 나올 수 있다(180일 안) |
| `needs_check` | `search_snippet` 검색 결과 발췌만 봄 | "확인 필요 후보"로만 보인다 |

둘 다 `checked_on`(확인일)과 `evidence_urls`(본 주소)가 있어야 한다. 페이지를 열지 못했으면 아무리 확실해 보여도 `needs_check`다.

## 병원 `registry/hospitals.json`

```json
{"id": "example-hospital", "name": "공식 이름", "aliases": ["줄임말"], "region": "서울", "url": "https://…",
 "centers": [{"name": "부정맥센터", "focus": ["부정맥"], "status": "needs_check"}],
 "tests": [{"name": "기립경검사", "status": "needs_check"}],
 "verification": {"status": "needs_check", "method": "search_snippet", "checked_on": "2026-12-26", "evidence_urls": ["https://…"]}}
```

## 의료진 `registry/doctors.json`

공식 페이지에 공개된 직업 정보만 적는다. 개인 연락처, 사진, 평판은 넣지 않는다.

```json
{"id": "병원-과-번호", "name": "…", "hospital_id": "example-hospital", "department": "심장내과", "position": "교수",
 "official_focus": ["공식 페이지에 적힌 말 그대로"], "papers": [], "affiliation": {"status": "current"},
 "first_visit": {"status": "unknown"}, "restrictions": null, "official_url": "https://…", "uncertain": ["초진 여부"],
 "verification": {"status": "verified", "method": "official_page_opened", "checked_on": "2026-12-26", "evidence_urls": ["https://…"]}}
```

- 논문은 진료 분야의 근거가 아니다. 논문만 맞는 사람은 추천에서 빠지고 이유가 표시된다.
- 소속이 바뀌면 옛 항목을 지우지 않고 `affiliation`을 `{"status": "moved", "note": "…"}`로 바꾼 뒤 새 항목을 만든다.
- 이름이 같은 사람이 있으면 결과에 자동으로 알린다.
- 페이지에서 확인하지 못한 것은 `uncertain`에 적는다.

## 장비 `registry/devices.json`

`id`, `name`, `manufacturer`, `category`, `verification`이 필수다. 제조사 매뉴얼이나 허가 정보를 직접 연 경우만 `verified`다. 병원에 그 장비가 있다는 사실과 내 검사에 그 장비가 쓰였다는 사실은 다르다.

## 추천 순서

임상적 질문 → 공식 진료 분야 → 진료과 → 병원의 클리닉과 검사 → 초진 가능 → 연구 → 이름순. 명성과 순위는 쓰지 않는다. 점수도 보여 주지 않는다.

## 공공 자료

직접 내려받아 쓰려면 이용 조건과 인증키를 먼저 확인한다. 아래는 아직 연결하지 않았다.

- 공공데이터포털 15001699: 건강보험심사평가원 병원정보
- 공공데이터포털 15073875: 식품의약품안전처 의료기기 품목허가
- 임상진료지침정보센터 guideline.or.kr

고친 뒤에는 `python3 scripts/build_index.py`를 실행한다.
