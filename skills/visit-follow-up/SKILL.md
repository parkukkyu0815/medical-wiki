---
name: visit-follow-up
description: 진료 뒤 들은 말, 처방, 검사 예약을 기록하고 다음 일을 정리한다.
---

# visit-follow-up

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

기억이 흐려지기 전에 진료 내용을 남기고 이전 분석을 고친다.

## 사용 조건

- 진료를 받고 왔다고 할 때

## 필요한 입력

- 의료진이 한 말
- 새 처방과 검사 예약

## 참고할 데이터

- 진료 전 만든 질문 목록
- 미해결 문제

## 실행 순서

1. 들은 말을 그대로 적고 `clinician_statement` + `patient_recall_of_clinician`으로 저장한다.
2. 의무기록이나 소견서를 받으면 그때 `clinician_record`로 새로 추가한다.
3. 처방은 medication-management로, 검사 예약은 `test_order`(planned)로 적는다.
4. 취소된 검사는 `cancelled`로 추가한다. 되살리지 말고 새 일정을 만든다.
5. 답을 얻은 미해결 문제는 `resolved`로 정정한다.
6. `medwiki hypothesis recheck`로 가설을 다시 본다.

## 활용할 프로그램

- `medwiki add`
- `medwiki hypothesis recheck`
- `medwiki missing`

## 검증 규칙

- '의심된다'는 말을 확진으로 적지 않는다

## 오류 처리

- 기억이 엇갈리면 두 가지를 모두 적고 확인할 것으로 남긴다

## 출력 규격

기록한 것, 답을 얻은 질문, 남은 질문, 다음 일정

## 완료 조건

- 질문마다 답을 얻었는지 표시됨

## 사용 예시

> 진료 보고 왔어. 3개월 뒤에 다시 검사하재.

말씀을 기억에 따른 소견으로, 검사는 예정으로 기록한다.
