---
name: hypothesis-management
description: AI나 사람이 세운 가설을 근거, 반증, 변경 이력과 함께 관리한다.
---

# hypothesis-management

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

가설을 사실과 분리하고, 새 정보가 오면 다시 볼 수 있게 한다.

## 사용 조건

- 분석에서 남길 만한 가설이 나왔을 때
- 새 기록이 추가된 뒤

## 필요한 입력

- 가설 내용
- 지지·반대 근거의 번호

## 참고할 데이터

- `analysis/hypotheses.json`
- `docs/DATA_MODEL.md`의 가설 형식

## 실행 순서

1. JSON으로 쓴다: title, supporting, opposing(없으면 opposing_search에 어디서 어떻게 찾았는지), alternatives, unexplained, missing, next_checks, certainty(low·moderate·high), author_type.
2. `medwiki hypothesis add --file h.json`으로 저장한다.
3. 기록이 늘면 `medwiki hypothesis recheck`로 다시 볼 가설을 찾는다.
4. 바꿀 때는 `medwiki hypothesis update <번호> --file patch.json --reason "<이유>"`를 쓴다. 이전 값은 이력에 남는다.
5. 의료진이 다른 원인을 확인하면 `status: closed`로 바꾸고 이유를 적는다.

## 활용할 프로그램

- `medwiki hypothesis add`
- `medwiki hypothesis update`
- `medwiki hypothesis recheck`

## 검증 규칙

- 반대 근거나 찾아본 기록이 없으면 저장되지 않는다
- 퍼센트가 들어가면 저장되지 않는다

## 오류 처리

- 근거로 쓴 기록이 정정되면 다시 검토한다

## 출력 규격

가설 번호, 상태, 지지·반대 요약, 다음에 확인할 것

## 완료 조건

- validate의 'AI 내용과 사실 분리'와 '근거 수준'에 FAIL 없음

## 사용 예시

> 그 가설, 이번 검사 결과로 바뀌었어?

recheck로 관련 결과를 찾아 지지인지 반대인지 추가하고 변경 이유를 남긴다.
