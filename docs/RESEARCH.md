# 선행 프로젝트 조사

조사일 2026-12-26. "직접 확인"은 저장소를 내려받아 README, 라이선스 파일, 폴더 구조와 관련 코드를 읽었다는 뜻이다. 코드 전체를 정독하거나 실행한 것은 아니다.

## 직접 확인한 프로젝트

| 프로젝트 | 확인한 커밋 | 라이선스 | 가져온 것 | 다르게 만든 것 | 쓰지 않은 것 |
|---|---|---|---|---|---|
| karpathy LLM Wiki (gist) | 기록하지 못함 | 명시 확인 못 함 | 원본·위키·규칙을 나누는 생각 | 위키를 AI가 직접 고치지 않고 원장에서 다시 만든다 | 문장과 코드 |
| [SamurAIGPT/llm-wiki-agent](https://github.com/SamurAIGPT/llm-wiki-agent) | a9aaea1c | MIT | AGENTS·CLAUDE·GEMINI.md를 함께 두는 방식 | 지침 본문은 한 곳에만 두고 나머지는 가리키기만 한다 | AI가 위키 본문을 자유롭게 쓰는 구조, 그래프 화면 |
| [gtr36/personal-health-graph](https://github.com/gtr36/personal-health-graph) | b670257d | MIT | 보고서와 원본을 따로 대조하는 감사, "추정하지 말고 계산", 읽을 수 없음 표시 | 미확인(UNVERIFIED)을 정식 상태로 두고 전체 결과에 반영한다 | 그래프 저장 방식 |
| [JOY-SWang/health-timeline](https://github.com/JOY-SWang/health-timeline) | c1bcd447 | MIT | 추가 전용 사건, 정정으로 대체, 옮겨 적은 정확도와 사실 여부의 구분 | 해시 사슬, 철회 기록, 사람 대조 기록을 더했다 | 코드 |
| [dariaminsky/ai-patient-toolkit](https://github.com/dariaminsky/ai-patient-toolkit) | 490b5876 | 문서 CC BY 4.0, 템플릿 MIT | 출처 등급을 드러내는 표기 | 근거 성격을 스키마로 강제한다 | 문서 문장 |
| [monarch-initiative/dismech](https://github.com/monarch-initiative/dismech) | 800e4a3f | BSD-3, 제3자 고지는 NOTICE | 인용문이 원문에 글자 그대로 있는지 대조하는 방식. 대조할 원문으로 `references_cache` 사용. LOINC 코드·명칭 12개 확인 | 문장이 바뀌면 확인 기록이 자동으로 사라진다 | 질병 기전 데이터와 초록 전문(복제하지 않음) |
| [google-deepmind/science-skills](https://github.com/google-deepmind/science-skills) | 370f8f33 | Apache-2.0, 데이터별 약관 별도 | Skill 하나가 한 가지 일을 하는 구조, 요청 간격 지키기 | 외부 요청 전에 개인 표현을 빼는 단계 | 코드 |
| [cqframework/clinical_quality_language](https://github.com/cqframework/clinical_quality_language) | 1035ab24 | Apache-2.0 | 3값 논리로 조건을 평가하는 원칙 | JSON 조건식과 약 100줄의 평가기 | Java·Kotlin 실행기(아래 참고) |
| [openstax/osbooks-anatomy-physiology](https://github.com/openstax/osbooks-anatomy-physiology) | f2737623 | CC BY-NC-SA 4.0 | 링크 | — | 본문 복제 |
| [Vanderbilt 내과 핸드북](https://vanderbilt-internal-medicine.github.io) | d0f01087 | 라이선스 파일 없음 | 링크 | — | 재사용 |
| djibe/recommandations-medicales | 28d2fe6d | CC BY-NC 4.0, 동의 없는 AI 도구 사용 금지 | 없음 | — | **전부 사용하지 않음** |
| [obophenotype/human-phenotype-ontology](https://github.com/obophenotype/human-phenotype-ontology) | c4d36cbb | 자체 약관 | 식별자 2개만 확인 | — | 온톨로지 파일 |

## 분야별 검토

| 분야 | 본 것 | 결론 |
|---|---|---|
| 개인 건강기록(PHR) | health-timeline, personal-health-graph | 서버 없이 Git으로 이력을 남기는 쪽을 택했다. 기관에서 자동으로 가져오는 기능은 없다 |
| AI 의학 지식베이스 | LLM Wiki, dismech | 주장마다 근거 문장을 붙이고 기계로 대조한다 |
| 의료용 Agent Skill | science-skills. Aperivue/medsci-skills와 aipoch/medical-research-skills는 검색 결과로만 확인 | 구조만 참고했다. 뒤의 둘은 코드를 보지 못했다 |
| 임상 추론, 의사결정 지원 | CQL | 진단을 내리지 않고 "기준에 비추어 무엇이 비었는지"만 보여 준다 |
| 근거중심의학 | 연구 종류에 따른 구분 | PubMed 출판 종류를 옮긴 거친 구분이다. GRADE 평가가 아니다 |
| 의학 지식 그래프 | dismech, HPO | 문서끼리의 `related`와 증상 묶음이면 지금 규모에 충분하다. 그래프 DB는 쓰지 않는다 |
| 데이터 검증 | JSON Schema, Pydantic, Hypothesis | 개인 저장소가 설치 없이 돌아야 하므로 자체 검증기를 쓰고 CI에서 `jsonschema`와 판정을 대조한다. Pydantic은 넣지 않았다 |
| 지침의 코드화 | CQL, GuidelineForge(검색 결과만) | 미측정을 거짓으로 채우지 않는다는 원칙이 같다 |
| FHIR | HAPI FHIR 검증기(검색 결과만) | 개인 사용에 비해 크다. 지금은 내보내기를 만들지 않았고 [ROADMAP](../ROADMAP.md)에 두었다 |
| Lean 4 의료 형식화 | MedLean 논문 소개(검색 결과만) | 의학적 옳음이 아니라 판정 규칙의 성질만 증명한다 |
| 문헌 자동화 | E-utilities 안내, science-skills | PubMed만 자동 수집한다. 나머지는 [AUTOMATION](AUTOMATION.md) 참고 |

## CQL 실행기를 넣지 않은 이유

CQL은 임상 규칙을 적는 표준이고 3값 논리도 갖췄다. 다만 참조 구현이 Java·Kotlin이고 FHIR 자료 모형이 필요하다. 이 저장소의 기준은 다섯 개이고 모두 "검사값 비교"와 "예/아니요 사실"로 적을 수 있어, 설치가 필요 없는 JSON 조건식을 택했다. 대신 Lean 4와 Z3로 평가 규칙을 증명한다. 기준이 수십 개로 늘거나 병원 시스템과 주고받아야 하면 CQL로 옮기는 편이 낫다.
