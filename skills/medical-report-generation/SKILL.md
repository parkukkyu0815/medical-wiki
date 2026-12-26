---
name: medical-report-generation
description: 전체 요약, 기간별 병력, 비교표, 그래프, 진료용 한 장 자료를 만든다.
---

# medical-report-generation

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

읽는 사람과 목적에 맞는 문서를 기록에서 바로 만든다.

## 사용 조건

- 요약, 표, 그래프, 문서를 달라고 할 때

## 필요한 입력

- 누가 읽는지(본인, 의료진)
- 범위

## 참고할 데이터

- `wiki/`
- `medwiki` 출력

## 실행 순서

1. 읽는 사람을 정한다. 의료진용은 사실만, 본인용은 쉬운 설명을 더한다.
2. 알맞은 명령을 고른다: 전체·기간 `summary`, 비교 `compare`, 추세 `chart`, 약 전후 `med-effect`, 진료용 `report`.
3. 출력의 숫자를 바꾸지 않는다. 설명 문장만 덧붙인다.
4. 그래프에서 끊긴 선은 조건이 달라 잇지 않은 것이라고 알린다.
5. 만든 파일은 `reports/`에 둔다.

## 활용할 프로그램

- `medwiki summary`
- `medwiki compare`
- `medwiki chart`
- `medwiki med-effect`
- `medwiki report`

## 검증 규칙

- 검증 상태가 PASS가 아니면 문서에 드러나야 한다
- 가설은 본인용에만, '사실이 아님' 표시와 함께 쓴다

## 오류 처리

- 점이 하나뿐인 그래프는 추세를 말하지 않는다

## 출력 규격

요청한 문서와 파일 위치, 검증 상태

## 완료 조건

- 숫자가 원장과 같음

## 사용 예시

> 콜레스테롤 변화를 그래프로 보여 줘.

`chart --test ldl_cholesterol`로 만들고 조건이 다른 구간을 설명한다.
