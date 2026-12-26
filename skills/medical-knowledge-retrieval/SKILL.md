---
name: medical-knowledge-retrieval
description: 질환, 검사, 증상에 대한 공용 지식 문서를 찾아 근거와 함께 설명한다.
---

# medical-knowledge-retrieval

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

필요한 문서만 골라 확인된 주장으로 답한다.

## 사용 조건

- '이게 무슨 병이야', '무슨 뜻이야' 같은 질문

## 필요한 입력

- 질문
- 관련 기록(있으면)

## 참고할 데이터

- `knowledge-cache/`
- `knowledge.lock.json`
- 공용 `dist/index.json`

## 실행 순서

1. `medwiki ask "<질문>"`이나 `medwiki knowledge search`로 문서를 고른다.
2. `medwiki knowledge show <문서>`로 필요한 문서만 읽는다. 전체를 한꺼번에 읽지 않는다.
3. 캐시에 없으면 `knowledge sync --add <문서>`로 받는다.
4. 확인된 주장과 미확인 주장을 구분해 설명한다.
5. 문서가 없거나 모자라면 medical-literature-research로 간다.
6. 공용 문서에 없던 일반 주제는 `medwiki knowledge candidate`로 남긴다.

## 활용할 프로그램

- `medwiki ask`
- `medwiki knowledge search`
- `medwiki knowledge show`
- `medwiki knowledge candidate`

## 검증 규칙

- 동기화가 실패했거나 오래됐으면 그 사실을 밝힌다
- 초안 문서는 근거로 쓰지 않는다

## 오류 처리

- 접근할 수 없으면 캐시로 답하고 '최신인지 확인하지 못함'이라고 적는다

## 출력 규격

쉬운 설명, 근거(문서#주장, PMID), 내 기록과 닿는 부분, 모르는 부분

## 완료 조건

- 의학 주장마다 근거 또는 '미확인' 표시가 있음

## 사용 예시

> 페리틴이 낮다는 게 무슨 뜻이야?

철 결핍 문서의 확인된 주장으로 설명하고, 염증이 있으면 정상처럼 보일 수 있다는 한계도 말한다.
