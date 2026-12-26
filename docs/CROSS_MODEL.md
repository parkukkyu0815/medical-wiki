# 여러 AI로 이어 쓰기

ChatGPT, Claude, Gemini 가운데 무엇을 써도 기록은 저장소에 남는다. 지침은 하나(`skills/_common/RULES.md`)이고 AI마다 읽는 파일 이름만 다르다.

| 쓰는 곳 | 먼저 읽는 파일 | 저장소를 고칠 수 있나 |
|---|---|---|
| Claude Code | `CLAUDE.md` → `AGENTS.md` | 예 |
| Codex | `AGENTS.md` | 예 |
| Gemini CLI | `GEMINI.md` → `AGENTS.md` | 예 |
| ChatGPT·Claude·Gemini 채팅 | 사용자가 준 파일 | 대개 아니요 |

채팅에서 GitHub를 연결했을 때 어디까지 읽고 쓸 수 있는지는 서비스와 요금제에 따라 다르고 자주 바뀐다. AI가 "저장했다"고 말해도 저장소에 커밋이 생겼는지 직접 확인한다.

## 고칠 수 없는 채팅에서 쓰기

1. 저장소를 고칠 수 있는 AI에게 말한다: "이 질문을 다른 AI에게 물어볼 수 있게 정리해 줘."
2. `handoff/`에 여섯 파일이 생긴다. 채팅에 올린다.

| 파일 | 내용 |
|---|---|
| `chat-context.md` | 먼저 읽을 지침과 기준 판 |
| `patient-summary.md` | 요약 |
| `relevant-evidence.md` | 질문과 관련된 기록과 사건 번호 |
| `knowledge-context.md` | 관련 지식 문서 |
| `handoff.md` | 지금까지 한 일과 남은 일 |
| `proposed-change.json` | 채팅이 채워 돌려줄 변경안 양식 |

3. 채팅이 돌려준 `proposed-change.json`을 저장소를 고칠 수 있는 AI에게 준다: "이 변경안을 검사하고 적용해 줘."

## 적용할 때 확인하는 것

환자가 같은가, 만든 뒤 파일이 바뀌지 않았는가(검사합이 있을 때), 기준 판이 이 저장소에 실제로 있었는가, 그 뒤에 같은 기록이 정정되지 않았는가, 이미 있는 기록인가. 하나라도 어긋나면 아무것도 쓰지 않는다. 기준 판이 오래됐어도 충돌이 없으면 알리고 적용한다.

## 시험해 본 것과 아닌 것

파일 형식과 적용 절차는 자동 시험으로 확인했다([SCENARIO_RESULTS.md](SCENARIO_RESULTS.md) 8번). **ChatGPT와 Gemini에서 직접 돌려 보지는 않았다.** 시나리오의 "다른 모델"은 같은 형식의 파일을 만들어 넣은 모의 실행이다.
