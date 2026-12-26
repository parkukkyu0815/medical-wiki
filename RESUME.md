# 이어서 작업하기

다른 세션이나 다른 AI가 이 저장소의 작업을 이어받을 때 읽는다. 개인 기록 작업이라면 여기가 아니라 개인 저장소에서 한다.

1. `AGENTS.md`와 `skills/_common/RULES.md`를 읽는다.
2. [PROJECT_STATE](PROJECT_STATE.md)에서 지금 있는 것을, [KNOWN_ISSUES](KNOWN_ISSUES.md)에서 안 되는 것을 본다.
3. [NEXT_ACTIONS](NEXT_ACTIONS.md)에서 할 일을 고른다.
4. 바꾸기 전에 지금 상태가 정상인지 본다.

```bash
pip install -r requirements-dev.txt && python3 scripts/build_index.py --check && python3 -m pytest -q -n auto
```

5. 고친 뒤 [MAINTENANCE](docs/MAINTENANCE.md)의 세 검사를 하고, 바뀐 상태를 `PROJECT_STATE.md`와 `CHANGELOG.md`에 적는다.

## 놓치기 쉬운 것

- `dist/`, `knowledge/wiki/`, `registry/wiki/`는 직접 고치지 않는다. 다음 빌드에서 사라진다.
- 지식 문서의 인용문을 한 글자라도 바꾸면 확인 기록이 사라진다. `python3 -m medwiki literature verify-quotes`나 `scripts/verify_quotes.py`로 다시 대조한다.
- 개인 저장소가 쓰는 이름은 바꾸지 않는다(MAINTENANCE의 "바꾸면 안 되는 것").
- Lean이 없으면 진리표 시험 1건이 건너뛰어진다. 통과가 아니다. 설치법은 MAINTENANCE에 있다.
