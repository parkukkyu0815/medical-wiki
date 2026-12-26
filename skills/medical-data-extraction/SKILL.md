---
name: medical-data-extraction
description: 등록한 문서에서 검사, 진단, 처방, 소견을 원문 인용과 함께 사건으로 뽑는다.
---

# medical-data-extraction

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

문서의 사실을 하나씩 나눠 출처와 위치가 붙은 사건으로 만든다.

## 사용 조건

- 원본이 등록된 뒤
- `extract`가 만든 초안을 다듬을 때

## 필요한 입력

- 묶음 초안(batch.json) 또는 문서 내용

## 참고할 데이터

- `docs/DATA_MODEL.md`
- `tools/medwiki/data/schemas/record.schema.json`

## 실행 순서

1. 초안의 `events`를 문서와 한 줄씩 견준다. 검사명 앞뒤로 다른 글자가 붙었는지 본다.
2. 날짜를 종류별로 나눠 채운다: 채취일 `collected`, 시행일 `performed`, 보고일 `reported`, 진료일 `visit`. 하나만 적혀 있으면 하나만 적는다.
3. 한 사건에 한 사실만 담는다. 인용문 `quote`는 값과 단위가 함께 있는 원문 줄 그대로 쓴다. 단위가 표 머리에만 있으면 `unit_quote`에 적는다.
4. 장비, 검사 방법, 자세, 공복 여부, 검체는 문서에 적힌 것만 채운다. 장비 이름이 흐리면 `device.status: uncertain`이다.
5. 판독 문장은 `imaging_report`, 의료진 소견은 `clinician_statement`, 예정·취소된 검사는 `test_order`로 나눈다.
6. `medwiki add --file batch.json --dry-run`으로 막힌 것이 없는지 보고 추가한다.

## 활용할 프로그램

- `medwiki extract`
- `medwiki add --dry-run`
- `medwiki add`

## 검증 규칙

- `quote` 안에 값과 단위가 실제로 있어야 한다
- 검사 예정은 결과가 아니다. 취소된 검사에 결과를 붙일 수 없다

## 오류 처리

- FAIL이 나오면 값을 바꾸지 말고 원본을 다시 본다
- 검사 항목 표에 없는 항목은 `test_key` 없이 넣는다. 단위 검사는 UNVERIFIED로 남는다

## 출력 규격

추가한 사건 수와 종류, 건너뛴 중복, 확인하지 못한 항목

## 완료 조건

- 모든 사건에 출처와 인용이 있음
- validate에 새 FAIL이 없음

## 사용 예시

> 이 결과지에서 수치만 뽑아 줘.

표의 각 줄을 사건으로 만들고, 단위가 없는 줄은 '단위를 확인해야 할 줄'로 따로 보여 준다.
