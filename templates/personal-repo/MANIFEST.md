# 폴더 안내

| 위치 | 내용 | 누가 고치나 |
|---|---|---|
| `patient.json` | 가명, 동의 날짜, 공용 지식 저장소 주소 | 사용자 |
| `records/ledger.jsonl` | 모든 사실의 기준 기록. 추가만 된다 | `medwiki add` |
| `originals/` | 원본 문서(Git 제외) | `medwiki add`가 복사 |
| `wiki/` | 사람이 읽는 화면 | 자동 생성 |
| `analysis/hypotheses.json` | 가설(사실 아님) | `medwiki hypothesis` |
| `analysis/review-queue.json` | 다시 볼 분석 | 자동, `knowledge reviewed` |
| `analysis-history/` | 당시 판에 묶인 분석. 고치지 않는다 | `medwiki save-analysis` |
| `knowledge.lock.json` | 쓰고 있는 공용 지식의 커밋과 해시 | `medwiki knowledge sync` |
| `knowledge-references.json` | 어떤 지식이 어떤 기록과 관련되는지 | 〃 |
| `knowledge-cache/` | 관련 지식 사본 | 〃 |
| `reports/` | 진료 준비 자료 | `medwiki report` |
| `wearables/` | 웨어러블 하루 요약 | `medwiki apple-health` |
| `skills/`, `tools/medwiki/`, `docs/` | 공용 저장소에서 온 도구 사본 | `new_personal_repo.py --upgrade` |
| `tools/installed.json` | 도구 사본의 출처 커밋과 해시 | 자동 |

`.claude/skills`와 `.agents/skills`는 `skills/`를 가리키는 연결이다.
