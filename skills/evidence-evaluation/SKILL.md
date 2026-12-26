---
name: evidence-evaluation
description: 근거의 종류와 질, 내 상황에 맞는지를 평가한다.
---

# evidence-evaluation

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

어떤 근거를 얼마나 믿을지 밝힌다.

## 사용 조건

- 논문이나 지침을 결론에 쓰기 전
- 근거가 서로 다를 때

## 필요한 입력

- 근거 원문

## 참고할 데이터

- 근거 수준 목록: guideline, consensus, systematic_review, rct, cohort, case_control, cross_sectional, case_report, review, expert_opinion, unknown

## 실행 순서

1. 연구 종류를 확인하고 수준을 붙인다. 모르면 `unknown`이다.
2. 대상이 누구였는지 본다(나이, 성별, 중증도, 나라).
3. 결과의 크기와 불확실한 범위, 추적 기간, 탈락을 본다.
4. 이해관계, 조기 종료, 철회·정정 여부를 본다.
5. 내 질문에 직접 답하는지, 돌려 추론해야 하는지 적는다.
6. 근거끼리 다르면 대상과 정의가 달라서인지 먼저 살핀다.

## 활용할 프로그램

- `medwiki literature retractions`

## 검증 규칙

- 수준이 높아도 대상이 다르면 그대로 옮기지 않는다
- 증례나 종설만으로 강한 결론을 내지 않는다

## 오류 처리

- 전문을 볼 수 없으면 초록만 봤다고 적는다

## 출력 규격

근거별 수준, 대상, 핵심 결과, 한계, 적용 가능성

## 완료 조건

- 수준과 한계가 함께 적힘

## 사용 예시

> 이 논문을 믿어도 돼?

연구 종류와 대상, 한계를 말하고 사용자 상황과 다른 점을 짚는다.
