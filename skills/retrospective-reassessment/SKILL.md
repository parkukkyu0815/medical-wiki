---
name: retrospective-reassessment
description: 새 검사나 새 지식으로 이전 분석과 가설을 다시 본다.
---

# retrospective-reassessment

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

과거 판단을 그대로 두지 않고, 바뀐 이유를 남기며 고친다.

## 사용 조건

- `analysis/review-queue.json`에 열린 항목이 있을 때
- 새 결과가 가설과 관련될 때

## 필요한 입력

- 없음 또는 특정 분석

## 참고할 데이터

- `analysis-history/`
- `analysis/hypotheses.json`
- `wiki/index.md`의 재검토 목록

## 실행 순서

1. `medwiki knowledge sync`와 `medwiki hypothesis recheck`를 실행한다.
2. 분석마다 당시 쓴 문서 판과 사건을 지금 것과 견준다(파일에 해시가 있다).
3. 무엇이 바뀌었는지 적고 결론이 유지·약화·강화·폐기되는지 정한다. 이유를 근거로 댄다.
4. 새 분석을 `replaces`에 이전 파일 이름을 넣어 저장한다. 이전 파일은 고치지 않는다.
5. 가설은 update로 고친다.
6. `medwiki knowledge reviewed <대상> --note "..."`로 닫는다.

## 활용할 프로그램

- `medwiki hypothesis recheck`
- `medwiki save-analysis`
- `medwiki knowledge reviewed`

## 검증 규칙

- 새 논문 하나로 결론을 뒤집지 않는다
- 철회된 논문이 근거였다면 그 근거를 뺀 상태로 다시 판단한다

## 오류 처리

- 판단할 근거가 모자라면 '유지하되 불확실'로 두고 필요한 정보를 적는다

## 출력 규격

분석별 이전 결론, 바뀐 것, 새 결론, 근거

## 완료 조건

- 열린 재검토 항목마다 결정이 있음

## 사용 예시

> 새 연구를 보면 예전 분석 중에 바뀔 게 있어?

바뀐 문서를 쓴 분석을 찾아 하나씩 다시 판단하고 이유를 적는다.
