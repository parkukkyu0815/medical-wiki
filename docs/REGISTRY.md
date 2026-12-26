# 병원·의료진·장비 등록 방법

## 두 가지 상태

| `verification.status` | `method` | 쓰임 |
|---|---|---|
| `verified` | `official_page_opened` 공식 페이지를 직접 열어 읽음 | 추천에 나올 수 있다(180일 안) |
| `needs_check` | `search_snippet` 검색 결과 발췌만 봄 | "확인 필요 후보"로만 보인다 |

| `needs_check` | `missing_from_official_list` 전에는 있었는데 공식 목록에서 사라짐 | "확인 필요 후보"로만 보인다 |

모두 `checked_on`(확인일)과 `evidence_urls`(본 주소)가 있어야 한다. 페이지를 열지 못했으면 아무리 확실해 보여도 `needs_check`다.

## 병원 `registry/hospitals.json`

```json
{"id": "example-hospital", "name": "공식 이름", "aliases": ["줄임말"], "region": "서울", "url": "https://…",
 "centers": [{"name": "부정맥센터", "focus": ["부정맥"], "status": "needs_check"}],
 "tests": [{"name": "기립경검사", "status": "needs_check", "url": "https://…"}],
 "address": "…", "phone": "…", "first_visit": "초진 안내 요지", "referral": "의뢰서 안내 요지", "booking": "https://…", "branches": null, "uncertain": ["확인하지 못한 것"],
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

## 한꺼번에 다시 확인하기

`scripts/collect_registry.py`가 병원 공식 의료진 목록을 열어 이름, 과, 직책, 진료 분야만 옮긴다. 사진, 학력, 면허번호, 연락처는 저장하지 않는다. robots.txt가 막은 주소는 열지 않고, 한 병원에 0.7초 이상 간격을 둔다.

```bash
python3 scripts/collect_registry.py --only asan --dry-run
```

```bash
python3 scripts/collect_registry.py
```

- `--dry-run`은 저장하지 않는다. `--only`는 여러 번 쓸 수 있다.
- 목록에서 사라진 사람은 지우지 않고 `needs_check`로 바꾼다.
- 세브란스 두 병원은 목록 주소를 robots.txt가 막고 있어 `registry/profile_pages.json`에 적은 개인 공식 프로필만 하나씩 연다. 사람을 더하려면 이 파일에 주소를 더한다.
- `실패 … 읽은 사람 없음`이 나오면 페이지 구조가 바뀐 것이다. 그 과의 기존 자료는 그대로 두고 읽는 함수를 고친다.
- 서울대학교병원과 경희대학교병원은 만들 때 연결이 되지 않아 `needs_check`로만 등록되어 있다.

## 장비 `registry/devices.json`

`id`, `name`, `manufacturer`, `category`, `doc`(관련 지식 문서), `verification`이 필수다. `models`가 기록의 모델명과 같아야 '모델 일치'로 잇는다. `medwiki device`가 이 목록을 쓴다. 제조사 매뉴얼이나 허가 정보를 직접 연 경우만 `verified`다. 병원에 그 장비가 있다는 사실과 내 검사에 그 장비가 쓰였다는 사실은 다르다.

## 추천 순서

질문과 관련 깊은 진료과 → 질문에 직접 나온 공식 진료 분야 → 겹치는 진료 분야 수 → 병원의 클리닉과 검사 → 초진 가능 → 연구 → 이름순. 명성과 순위는 쓰지 않는다. 점수도 보여 주지 않는다. 한 병원에 몰리지 않게 병원마다 돌아가며 10명까지 보이고, 나머지 수를 함께 알린다(`--limit 0`은 모두).

## 공공 자료

직접 내려받아 쓰려면 이용 조건과 인증키를 먼저 확인한다. 아래는 아직 연결하지 않았다.

- 공공데이터포털 15001699: 건강보험심사평가원 병원정보
- 공공데이터포털 15073875: 식품의약품안전처 의료기기 품목허가
- 임상진료지침정보센터 guideline.or.kr

고친 뒤에는 `python3 scripts/build_index.py`를 실행한다.
