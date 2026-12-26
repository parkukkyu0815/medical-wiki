---
name: medical-record-audit
description: 기록 전체의 빠짐, 중복, 출처, 정정 이력을 정기적으로 점검한다.
---

# medical-record-audit

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

오래 쌓인 기록의 품질을 지킨다.

## 사용 조건

- 한 달에 한 번 또는 큰 진료 전
- 사용자가 점검을 요청할 때

## 필요한 입력

- 없음

## 참고할 데이터

- `wiki/corrections.md`
- `medwiki status`

## 실행 순서

1. `medwiki status`와 `medwiki validate`를 실행한다.
2. 원장 해시와 Git 이력 보존(데이터 구조 계층)을 확인한다.
3. 출처 없는 기록, 날짜 없는 기록, 예정일이 지난 검사, 중단 기록 없는 약을 모은다.
4. 무작위로 다섯 건을 골라 원본과 직접 견준다. 사용자가 확인하면 attest로 남긴다.
5. `git ls-files originals`가 README만 보이는지 확인한다.

## 활용할 프로그램

- `medwiki status`
- `medwiki validate`
- `medwiki missing`
- `medwiki show`

## 검증 규칙

- 오류를 지우지 말고 정정하거나 철회한다

## 오류 처리

- 원장이 손상됐다고 나오면 고치지 말고 Git의 이전 판을 찾아 사용자에게 보인다

## 출력 규격

점검 항목별 결과, 고친 것, 사용자가 확인할 것

## 완료 조건

- 무작위 표본 대조 결과가 남음

## 사용 예시

> 기록을 한번 점검해 줘.

검증 결과와 함께 '예정일이 지난 검사 2건은 받으셨나요?'처럼 묻는다.
