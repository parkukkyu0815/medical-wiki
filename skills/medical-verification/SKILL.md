---
name: medical-verification
description: 기록과 분석을 13계층으로 검증하고 결과를 정직하게 보고한다.
---

# medical-verification

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

틀린 것, 확인하지 못한 것, 사람이 봐야 할 것을 구분한다.

## 사용 조건

- 기록을 바꾼 직후
- 보고서나 인수인계를 만들기 전

## 필요한 입력

- 없음

## 참고할 데이터

- `docs/VERIFICATION.md`(공용)

## 실행 순서

1. `medwiki validate`를 실행한다.
2. FAIL은 원본을 확인해 바로잡는다. 값을 고칠 때는 정정 사건을 추가한다.
3. HUMAN_REVIEW_REQUIRED는 사용자에게 구체적으로 묻는다. 확인하면 `medwiki attest`로 남긴다.
4. UNVERIFIED는 왜 확인하지 못했는지 알린다. 원본이 없어서면 원본을 구할 방법을 말한다.
5. 커밋하기 전에 다시 실행한다.

## 활용할 프로그램

- `medwiki validate`
- `medwiki attest`
- `medwiki prove`

## 검증 규칙

- 다른 AI에게 다시 물어보는 것은 검증이 아니다
- '전체 상태'가 PASS가 아니면 통과했다고 하지 않는다

## 오류 처리

- 검증 프로그램을 실행할 수 없으면 '검증하지 못함'이라고 보고한다

## 출력 규격

전체 상태, 계층별 표, 처리한 것, 남은 것

## 완료 조건

- FAIL 0건 또는 남은 FAIL을 알림

## 사용 예시

> 제대로 들어갔는지 확인해 줘.

검증을 실행하고 '원문 대조 3건은 원본이 없어 확인하지 못했습니다'처럼 말한다.
