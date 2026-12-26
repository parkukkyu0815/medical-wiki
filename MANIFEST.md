# 폴더 안내

| 위치 | 내용 | 고치는 방법 |
|---|---|---|
| `AGENTS.md` | AI 지침의 진입점. `CLAUDE.md`, `GEMINI.md`는 이것을 가리킨다 | 직접 |
| `skills/_common/RULES.md` | 모든 AI가 따르는 공통 규칙 | 직접 |
| `skills/ROUTING.md`, `skills/*/SKILL.md` | 말에 맞는 Skill 고르기, Skill 35개 | 직접 |
| `src/medwiki/` | 도구. 표준 라이브러리만 사용 | 직접 + 시험 |
| `src/medwiki/data/` | 검사 항목, 진단 기준, 응급 표현, 증상 표현, 스키마 | 직접 + 시험 |
| `knowledge/src/` | 지식 문서 원본(YAML) | [KNOWLEDGE_GUIDE](docs/KNOWLEDGE_GUIDE.md) |
| `knowledge/verification.json` | 근거 문장 대조 기록 | `scripts/verify_quotes.py` |
| `knowledge/taxonomy.json` | 분류 체계 | 직접 |
| `knowledge/wiki/`, `knowledge/TAXONOMY.md` | 사람이 읽는 화면 | 자동 생성 |
| `dist/` | 개인 저장소가 읽는 인덱스와 문서 | 자동 생성 |
| `registry/*.json` | 병원, 의료진, 장비 | [REGISTRY](docs/REGISTRY.md) |
| `literature/` | 문헌 주제, 수집 상태, 검토 대기 | [AUTOMATION](docs/AUTOMATION.md) |
| `formal/` | Lean 4 증명과 진리표 | 기준 부분은 `scripts/gen_lean_criteria.py` |
| `templates/personal-repo/` | 개인 저장소 틀 | 직접 |
| `scripts/` | 개인 저장소 만들기, 빌드, 대조, 시나리오 | 직접 |
| `tests/` | 시험과 합성 환자 | 직접 |
| `examples/` | 합성 환자의 진료 자료 예제 | `scripts/run_scenarios.py --examples examples` |
| `docs/` | 설명서와 보고서 | 직접. `SCENARIO_RESULTS.md`는 자동 생성 |
| `PROJECT_STATE.md` `PROGRESS.md` `ROADMAP.md` `NEXT_ACTIONS.md` `DECISIONS.md` `KNOWN_ISSUES.md` `RESUME.md` `CHANGELOG.md` | 작업 상태 | 직접 |
