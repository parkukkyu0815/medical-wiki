---
name: research-monitoring
description: 주기적으로 모은 새 문헌과 철회·정정 알림을 검토해 공용 지식에 반영할지 정한다.
---

# research-monitoring

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

새 근거가 쌓이기만 하지 않고 검토되게 한다.

## 사용 조건

- 공용 저장소의 `literature/REVIEW_QUEUE.md`에 대기 항목이 있을 때

## 필요한 입력

- 없음

## 참고할 데이터

- `literature/review-queue.json`
- `literature/articles/`
- `docs/AUTOMATION.md`

## 실행 순서

1. 우선순위 0(인용한 논문의 철회)부터 처리한다.
2. 초록이나 본문을 직접 읽는다. 읽지 못하면 대기로 둔다.
3. 대상, 설계, 주요 결과, 한계를 `articles`의 `findings`와 `limitations`에 문장으로 적고 `reviewed`를 true로 한다.
4. 기존 문서와 같은지, 보태는지, 어긋나는지 정한다. 어긋나면 둘 다 적고 지침이 바뀌었는지 확인한다.
5. 반영하면 medical-wiki-maintenance로 문서를 고친다.
6. 대기 항목의 `status`를 done으로 바꾸고 결정을 `note`에 적는다.

## 활용할 프로그램

- `medwiki literature collect`
- `medwiki literature retractions`
- `medwiki literature verify-quotes`

## 검증 규칙

- 제목만 보고 결정하지 않는다
- 한 편으로 기존 지식을 없애지 않는다

## 오류 처리

- 수집이 실패한 주제는 다음 실행이 빠진 기간을 메운다. `state.json`의 last_error를 본다

## 출력 규격

처리한 항목별 결정(반영·보류·무관)과 이유

## 완료 조건

- 우선순위 0과 1이 모두 결정됨

## 사용 예시

> 새로 나온 논문들 검토해 줘.

철회 알림을 먼저 처리하고, 지침 → 체계적 고찰 순으로 초록을 읽어 반영 여부를 적는다.
