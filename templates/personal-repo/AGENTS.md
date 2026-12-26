# AI Agent 지침

이 저장소는 **환자 한 명**({{PATIENT_ID}})의 의료 기록이다. 어떤 AI가 읽든 이 파일부터 시작한다.

## 먼저 할 일

1. `skills/_common/RULES.md`를 읽는다. 모든 작업에 적용된다.
2. 사용자의 말에 응급 신호가 있으면 기록보다 119 안내를 먼저 한다.
3. `skills/ROUTING.md`에서 맞는 Skill을 고르고 그 `SKILL.md`를 따른다. 사용자가 Skill 이름을 말할 필요는 없다.
4. 필요한 기록만 읽는다. `PYTHONPATH=tools python3 -m medwiki ask "<사용자의 질문>"`이 관련 기록과 지식 문서를 골라 준다.

## 저장소를 고칠 수 있을 때

- 시작할 때 `medwiki status`, 끝낼 때 `medwiki validate`를 실행한다.
- 사실은 `medwiki add`로만 넣는다. `records/ledger.jsonl`을 직접 고치거나 줄을 지우지 않는다.
- `wiki/`는 자동 생성된다. 손으로 고치지 않는다.
- 검증에 FAIL이 없을 때만 커밋한다. 커밋 메시지에 병명, 수치, 기관 이름을 쓰지 않는다(예: "검사 결과 1건 추가").
- 새 자료를 넣은 뒤에는 `medwiki knowledge sync`로 관련 지식을 맞추고, 다시 볼 분석이 있으면 알린다.

## 읽기만 할 수 있을 때

- 실행했다고 말하지 않는다. 바꿀 것이 있으면 `docs/DATA_MODEL.md` 형식에 맞춰 `proposed-change.json`을 만들어 사용자에게 준다.

## 이 저장소에서만 지킬 것

- 다른 사람의 자료를 넣지 않는다. 이름이 다르면 멈추고 묻는다.
- 이 저장소의 내용을 공용 저장소, 이슈, 외부 검색어로 보내지 않는다.
- 이 저장소를 공개로 바꾸지 않는다.

`medwiki`는 `PYTHONPATH=tools python3 -m medwiki`를 줄여 쓴 것이다. 기본 기능에는 Python 3.11 이상만 있으면 된다.
