---
name: medical-wiki-maintenance
description: 공용 지식 문서를 새로 쓰거나 고치고 근거 문장을 대조한다.
---

# medical-wiki-maintenance

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

근거가 붙은 지식을 쌓고 낡은 내용을 고친다.

## 사용 조건

- 공용 저장소에서 문서를 추가·수정할 때
- 검토 대기 문헌을 반영할 때

## 필요한 입력

- 주제
- 직접 읽은 근거

## 참고할 데이터

- `knowledge/src/`
- `docs/KNOWLEDGE_GUIDE.md`
- `knowledge/TAXONOMY.md`

## 실행 순서

1. 같은 주제의 문서가 있는지 `medwiki knowledge search --knowledge .`로 찾는다.
2. YAML에 주장을 한 문장씩 쓴다. 근거가 있으면 p(PMID), q(원문 문장), l(수준)을 붙이고, 없으면 문장만 적는다(자동으로 미확인 표시).
3. 주장이 인용문보다 세지 않은지 본다. 인용문이 말하지 않은 숫자를 넣지 않는다.
4. `scripts/verify_quotes.py`로 문장이 원문에 있는지 대조한다.
5. 관련 문서의 `related`와 `terms`를 함께 고치고 `version`을 올린다.
6. `scripts/build_index.py` 후 `pytest`와 `medwiki privacy . --history`를 실행한다.

## 활용할 프로그램

- `scripts/verify_quotes.py`
- `scripts/build_index.py`
- `medwiki privacy`

## 검증 규칙

- 의료진이 검토하지 않은 문서를 `human_reviewed`로 하지 않는다
- 특정인의 증상 조합을 떠올리게 하는 문서를 만들지 않는다
- 교과서나 유료 논문의 문단을 옮기지 않는다

## 오류 처리

- 대조에 실패하면 인용을 고치거나 뺀다. 확인 기록을 손으로 만들지 않는다

## 출력 규격

바꾼 문서, 확인된 주장 수, 미확인 주장, 남은 상충

## 완료 조건

- verify_quotes 실패 0건
- build_index --check 통과

## 사용 예시

> 기립성 저혈압 문서에 새 지침을 반영해 줘.

지침 문장을 직접 확인해 주장을 고치고, 이전 내용과 다르면 둘 다 적고 이유를 남긴다.
