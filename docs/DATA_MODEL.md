# 데이터 형식

기준은 `src/medwiki/data/schemas/record.schema.json`(개인 저장소에서는 `tools/medwiki/...`)이다. 이 문서는 AI와 사람이 입력을 만들 때 보는 안내다.

## 원장: `records/ledger.jsonl`

한 줄에 한 항목이며 추가만 된다. 각 줄은 앞줄의 해시(`prev`)를 이어 받으므로, 중간을 고치거나 지우면 검증에서 드러난다.

| kind | 뜻 |
|---|---|
| `source` | 원본 자료 등록(파일은 해시만 남음) |
| `event` | 의료 사건 하나 |
| `retract` | 잘못 넣은 사건 철회(이유 필수, 원래 줄은 남음) |
| `attest` | 사람이 원본과 견준 결과 |

직접 쓰지 말고 `medwiki add`, `retract`, `attest`, `apply`를 쓴다. 마지막 줄의 해시가 그 시점의 **기준 판**이다.

## 입력 묶음: `medwiki add --file batch.json`

```json
{
  "sources": [
    {"ref": "@1", "file": "/path/결과지.pdf", "title": "2026년 3월 건강검진 결과지", "institution": "가람검진센터",
     "document_date": "2026-03-05", "patient_check": {"result": "matched", "basis": "이름과 출생연도 확인"}}
  ],
  "events": [
    {"type": "test_result", "title": "LDL 콜레스테롤", "assertion": "device_measurement",
     "dates": {"collected": "2026-03-05"}, "institution": "가람검진센터",
     "source": {"id": "@1", "page": 1, "quote": "LDL 콜레스테롤 142 mg/dL 0-130 H"},
     "data": {"name": "LDL 콜레스테롤", "value": "142", "unit": "mg/dL", "ref": {"low": "0", "high": "130"}, "flag": "H", "fasting": "yes"}}
  ]
}
```

- `ref`는 묶음 안에서만 쓰는 이름표다. 이미 등록된 출처는 `src-…` 번호를 그대로 쓴다.
- 수치는 문자열로 쓴다(`"13.20"`의 끝자리 0도 보존된다). 천 단위 쉼표는 뺀다.
- 사용자가 말로 알려 준 내용은 `{"ref": "@1", "kind": "conversation", "title": "2026-03-07 대화", "text": "사용자가 한 말 그대로", "patient_check": {"result": "matched"}}`로 등록하고, 사건의 `quote`에 그 말의 해당 부분을 쓴다.
- 같은 파일(해시)과 같은 사실은 자동으로 건너뛴다.
- FAIL이 하나라도 생기면 아무것도 쓰지 않는다. `--dry-run`으로 미리 볼 수 있다.

## 사건의 공통 항목

| 항목 | 설명 |
|---|---|
| `type` | 아래 표 |
| `title` | 짧은 제목 |
| `assertion` | `patient_experience` 본인 경험, `patient_recall_of_clinician` 의료진 말씀(본인 기억), `clinician_record` 의무기록, `device_measurement` 기기 측정값, `report_reading` 판독, `unconfirmed` 미확인 |
| `dates` | `occurred` 발생, `onset` 시작, `ended` 종료, `performed` 시행, `collected` 채취, `reported` 보고, `visit` 진료, `scheduled` 예정. `2026`, `2026-03`, `2026-03-05`, `2026-03-05T09:10` 모두 된다. 모르면 `{"unknown": true, "as_stated": "몇 년 전"}` |
| `source` | `id`, `page`, `quote`(원문 그대로), 단위가 표 머리에 있으면 `unit_quote` |
| `institution`, `note`, `uncertainty` | 선택 |
| `supersedes` + `change_reason` | 정정할 때. 이전 사건 번호의 목록과 이유 |
| `conflicts_with`, `related` | 다른 사건 번호 |

AI의 추정을 나타내는 `assertion` 값은 없다. 해석은 가설이나 분석으로 저장한다.

## 종류별 `data`

| type | 필수 | 자주 쓰는 항목 |
|---|---|---|
| `test_result` | `name` | `value`, `comparator`, `unit`, `value_text`, `ref{low,high,unit,text}`, `flag`, `specimen`, `method`, `posture`, `setting`, `fasting`(yes/no/unknown), `medications_at_test`, `device{status,manufacturer,model,…}`, `order_id` |
| `imaging_report` | `name` | `modality`, `body_part`, `findings`, `impression`, `posture`, `contrast`, `device`, `order_id` |
| `test_order` | `name`, `status`(planned/completed/cancelled) | `reason`, `order_id`(원래 일정) |
| `medication`, `supplement` | `name`, `action`(start/stop/resume/change/taking) | `ingredient`, `dose`, `frequency`, `reason` |
| `condition` | `name`, `clinical_status`(confirmed/suspected/ruled_out/resolved) | `codes[{system,code,verified_by}]`, `basis` |
| `allergy` | `substance`, `status`(present/absent/suspected) | `reaction`, `severity` |
| `symptom`, `symptom_episode` | `name` | `status`, `severity_0_10`, `duration`, `triggers`, `relief`, `posture`, `associated[]` |
| `clinician_statement` | `statement` | `department`, `topic`, `stance`(supports/opposes/uncertain) |
| `open_issue` | `question`, `status`(open/resolved) | `resolution` |
| `profile` | 없음 | `birth_year`, `sex`, `height_cm`, `region` |
| `family_history`, `procedure`, `hospitalization`, `adverse_reaction`, `lifestyle`, `checkup`, `encounter`, `prescription`, `immunization`, `appointment`, `visit_outcome`, `wearable_summary` | 없음 | 자유 형식. 원문의 말을 그대로 |

검사 이름이 항목 표(`data/tests.json`)와 하나로 맞으면 `test_key`가 자동으로 붙는다.

## 정정

이전 줄은 그대로 두고 새 사건을 추가한다.

```json
{"events": [{"type": "test_result", "title": "CRP", "assertion": "device_measurement", "dates": {"collected": "2026-03-05"},
  "source": {"id": "src-2026-03-05-1a2b3c4d", "page": 1, "quote": "CRP 12.0 mg/L"},
  "data": {"name": "CRP", "value": "12.0", "unit": "mg/L"},
  "supersedes": ["evt-0123456789ab"], "change_reason": "소수점을 빠뜨리고 120으로 입력함"}]}
```

값이 아니라 기록 자체가 잘못 들어왔으면 `medwiki retract <번호> --reason "..."`을 쓴다.

## 가설: `medwiki hypothesis add --file h.json`

```json
{
  "title": "기립성 저혈압 때문에 아침 어지럼이 생긴다",
  "author_type": "ai",
  "supporting": [{"text": "일어설 때마다 어지럽다고 기록됨", "event": "evt-0123456789ab"},
                 {"text": "정의: 선 뒤 3분 안에 수축기 20 이상 하강", "claim": "orthostatic-hypotension#c1"}],
  "opposing": [{"text": "앉은 상태의 혈압은 참고 범위 안", "event": "evt-ba9876543210"}],
  "alternatives": ["탈수", "부정맥", "이석증"],
  "unexplained": ["누워 있을 때의 두근거림"],
  "missing": ["선 상태에서 잰 혈압과 심박수"],
  "next_checks": ["의료진에게 기립 혈압 측정이 필요한지 묻기"],
  "certainty": "low"
}
```

`supporting`, `alternatives`, `certainty`(low/moderate/high)는 꼭 있어야 한다. 반대 근거를 찾지 못했으면 `opposing_search`에 어디서 어떤 말로 찾았는지 적는다. 확률이나 퍼센트를 쓰면 저장되지 않는다.

## 분석 보존: `medwiki save-analysis --file a.json`

```json
{"question": "LDL 변화의 의미", "answer": "…", "events": ["evt-…"], "docs": ["문서 번호"],
 "evidence": [{"text": "…", "claim": "문서#c1"}], "criteria": [], "verification": "PASS", "limits": "공복 여부를 모름"}
```

`criteria`에는 `medwiki criteria` 출력을 그대로 넣는다. 저장할 때 원장 판과 공용 지식 커밋이 함께 적힌다. 다시 분석하면 `replaces`에 이전 파일 이름을 적어 새로 저장한다.

## 변경안: `proposed-change.json`

읽기만 되는 채팅에서 기록을 바꾸고 싶을 때 쓴다. `base`는 받은 값을 그대로 둔다.

```json
{"format": "medwiki-change/1", "patient_id": "…", "base": {"ledger_head": "…", "ledger_seq": 12}, "created_at": "2026-03-07T00:00:00Z",
 "created_by": "모델 이름", "reason": "진료 내용 추가",
 "sources": [{"id": "src-2026-03-07-visit", "patient_id": "…", "kind": "conversation", "title": "…", "text": "…", "patient_check": {"result": "matched"}}],
 "events": [], "retract": [{"event_id": "evt-…", "reason": "…"}]}
```

`medwiki apply --file proposed-change.json --dry-run`으로 확인하고 적용한다. 환자, 기준 판, 중복, 이미 정정된 사건과의 충돌을 다시 본다.
