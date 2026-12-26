---
name: knowledge-synchronization
description: 공용 지식의 최신판을 확인하고 내 기록과 관련된 문서만 받아 온다.
---

# knowledge-synchronization

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

지식의 출처와 판을 고정하고 바뀐 내용이 이전 분석에 주는 영향을 찾는다.

## 사용 조건

- 새 기록을 추가한 뒤
- 분석하기 전에 마지막 동기화가 오래됐을 때

## 필요한 입력

- 없음(공용 저장소 주소는 patient.json)

## 참고할 데이터

- `knowledge.lock.json`
- `knowledge-references.json`
- `analysis/review-queue.json`

## 실행 순서

1. `medwiki knowledge status`로 마지막 동기화와 오래된 문서를 본다.
2. `medwiki knowledge sync`를 실행한다. 공용 저장소를 직접 받아 둔 경우 `--from <폴더>`를 쓴다.
3. `OFFLINE`이면 캐시로 이어가되 최신인지 모른다고 밝힌다.
4. `quarantined`가 있으면 이유를 사용자에게 알리고 그 문서는 쓰지 않는다.
5. `impact`가 있으면 retrospective-reassessment로 간다.

## 활용할 프로그램

- `medwiki knowledge sync`
- `medwiki knowledge status`

## 검증 규칙

- 분석에는 커밋 SHA가 남아야 한다(`save-analysis`가 기록한다)
- 개인 저장소의 내용을 공용 저장소로 보내지 않는다

## 오류 처리

- 해시가 다르면 받은 문서를 버리고 이전 판을 유지한다

## 출력 규격

받은 문서, 바뀐 문서, 커밋, 다시 볼 분석

## 완료 조건

- lock에 커밋 SHA가 있음

## 사용 예시

> 의학 지식을 최신으로 맞춰 줘.

동기화하고 바뀐 문서와 영향을 받는 이전 분석을 알려 준다.
