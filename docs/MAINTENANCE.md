# 유지보수

## 바꿀 때마다

```bash
python3 scripts/build_index.py --check && python3 scripts/gen_lean_criteria.py --check
```

```bash
python3 -m pytest -n auto
```

```bash
PYTHONPATH=src python3 -m medwiki privacy . --history
```

세 가지가 통과하면 커밋한다. 같은 검사를 CI가 다시 한다.

## 자주 하는 변경

| 하려는 일 | 고칠 곳 | 같이 할 일 |
|---|---|---|
| 지식 문서 | `knowledge/src/` | [KNOWLEDGE_GUIDE.md](KNOWLEDGE_GUIDE.md) |
| 병원·의료진 | `registry/*.json` | [REGISTRY.md](REGISTRY.md) |
| 검사 항목이나 단위 | `src/medwiki/data/tests.json` | 계수를 분자량이나 공인 식으로 따로 계산해 `tests/test_units.py`에 더한다 |
| 진단 기준 | `src/medwiki/data/criteria.json` | `gen_lean_criteria.py` → `lake build` → `lake exe truthtable > truth_table.txt` |
| 증상 표현 | `src/medwiki/data/symptoms.json` | 시나리오 실행 |
| 응급 표현 | `src/medwiki/data/redflags.json` | `tests/test_cases.py`의 `test_triage`에 예문 추가 |
| 공통 규칙 | `skills/_common/RULES.md` | 다른 파일에 같은 규칙을 다시 쓰지 않는다 |
| Skill | `skills/<이름>/SKILL.md`, `skills/ROUTING.md` | 없는 명령과 파일을 가리키면 테스트가 실패한다 |

## 바꾸면 안 되는 것

개인 저장소가 의존하는 이름: `python3 -m medwiki <명령>`, `templates/personal-repo/`, `scripts/new_personal_repo.py`의 두 인자, `dist/index.json`, `docs/PERSONAL_REPO_SETUP.md`. 사건 번호와 해시를 만드는 방식(`store.py`의 `event_id`, 원장 해시)을 바꾸면 기존 원장이 깨진다.

## 정기 점검

- 매주: [검토 대기 문헌](../literature/REVIEW_QUEUE.md)의 우선순위 0과 1
- 석 달마다: Actions가 꺼지지 않았는지, `registry`의 확인일이 180일을 넘지 않았는지(`python3 scripts/collect_registry.py`로 다시 확인)
- 해마다: LOINC 고지의 연도와 판, 국내 진료지침의 새 판

## Lean 설치

`formal/lean-toolchain`에 판이 적혀 있다. elan이 막힌 곳에서는 [v4.15.0 압축 파일](https://github.com/leanprover/lean4/releases/download/v4.15.0/lean-4.15.0-linux.tar.zst)을 풀고 `bin`을 PATH에 더한다. mathlib은 쓰지 않는다.
