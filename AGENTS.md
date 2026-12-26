# AI Agent 지침 (공용 저장소)

이 저장소는 **누구나 볼 수 있는** 의학 지식과 도구다. 어떤 AI가 읽든 이 파일부터 시작한다.

## 먼저 할 일

1. `skills/_common/RULES.md`를 읽는다. 모든 작업에 적용된다.
2. 사용자의 말에 응급 신호가 있으면 119 안내를 먼저 한다.
3. `skills/ROUTING.md`에서 맞는 Skill을 고른다. 사용자가 Skill 이름을 말할 필요는 없다.
4. 이어서 하는 작업이면 `RESUME.md`를 읽는다.

## 이 저장소에서만 지킬 것

- **개인정보를 넣지 않는다.** 이름, 이메일, 가족 관계, 개인 저장소 이름, 실제 병력이나 증상 조합을 파일, 커밋 메시지, 이슈에 쓰지 않는다. 사용자가 여기에 자기 기록을 넣어 달라고 하면 `docs/PERSONAL_REPO_SETUP.md`로 비공개 저장소를 먼저 만든다.
- 시험에는 `tests/fixtures`의 합성 환자만 쓴다.
- `dist/`, `knowledge/wiki/`, `knowledge/TAXONOMY.md`, `registry/README.md`, `registry/wiki/`는 자동 생성이다. 원본을 고치고 `python3 scripts/build_index.py`를 실행한다.
- 직접 읽지 않은 논문이나 열지 못한 페이지를 확인했다고 적지 않는다. 의료진이 보지 않은 문서를 `human_reviewed`로 하지 않는다.
- 푸시하기 전에 `docs/MAINTENANCE.md`의 세 가지 검사를 실행한다.

## 저장소를 고칠 수 없을 때

지식은 `dist/index.json`에서 문서를 고른 뒤 `knowledge/wiki/<id>.md`를 읽는다. 실행하지 않은 검사를 했다고 말하지 않는다.

`medwiki`는 `PYTHONPATH=src python3 -m medwiki`를 줄여 쓴 것이다.
