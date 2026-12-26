# 선행 프로젝트 조사 (1차, 2026-12-26)

직접 clone하여 README, 라이선스, 구조를 읽은 결과다. 코드 전체를 정독한 것은 아니다.

| 프로젝트 | 확인한 커밋 | 라이선스 | 판단 |
|---|---|---|---|
| karpathy LLM Wiki (gist) | 커밋 미기록 | 명시 확인 못 함 | 개념만 참고: 원본/위키/스키마 3계층, ingest·query·lint, index.md와 log.md |
| gtr36/personal-health-graph | b670257d | MIT | 이중 모드 사실 감사(보고서/원본), "추정하지 말고 계산", UNREADABLE 처리 참고 |
| JOY-SWang/health-timeline | c1bcd447 | MIT | 추가 전용 사건, supersede/dispute, 신뢰도=전사 충실도(사실 여부가 아님) 참고 |
| dariaminsky/ai-patient-toolkit | 490b5876 | 문서 CC BY 4.0, starter·템플릿 MIT | 출처 등급 표기, 묶음별 동의 절차 참고 |
| monarch-initiative/dismech | 800e4a3f | BSD-3 (LOINC 등 제3자 고지는 NOTICE) | 인용문이 초록에 실제로 있는지 대조하는 방식 채택. references_cache에 PubMed 초록 다수 |
| google-deepmind/science-skills | 370f8f33 | Apache-2.0 (데이터별 약관은 SKILL_LICENSES.md) | PubMed·Europe PMC Skill 구조 참고 |
| openstax/osbooks-anatomy-physiology | f2737623 | CC BY-NC-SA 4.0 | 본문 복제 금지, 링크·인용만 |
| vanderbilt-internal-medicine.github.io | d0f01087 | 라이선스 파일 없음, (c) VUMC | 재사용 금지, 링크만 |
| djibe/recommandations-medicales | 28d2fe6d | CC BY-NC 4.0, README가 동의 없는 AI 도구 사용을 금지 | 사용하지 않음 |
| obophenotype/human-phenotype-ontology | c4d36cbb | HPO 자체 라이선스(웹사이트) | 약관 확인 후 식별자만 사용. HP:0001962 두근거림, HP:0012668 미주신경성 실신 확인 |

## 추가로 찾은 프로젝트 (검색 결과만 확인, 코드 미검토)

- cqframework/clinical_quality_language (Apache-2.0), hapifhir FHIR validator wrapper (Apache-2.0)
- Astro-Han/karpathy-llm-wiki, SamurAIGPT/llm-wiki-agent (MIT)
- Aperivue/medsci-skills, aipoch/medical-research-skills (MIT)
- MedLean (arXiv 2612.06157): Lean 4 의료 검증 커널. GuidelineForge: 3값 논리로 미정의 조건을 거짓으로 채우지 않음

## 초록을 직접 읽은 문헌 (DisMech references_cache, 위 커밋)

POTS/IST/미주신경성 실신 25980576 · 심방세동 39680399, 40276326, 39674741 · 기립성 저혈압 40951129, 33687577 ·
Nutcracker 39362632, 36007798 · 당뇨병 39651986 · CKD 38490803 · 고혈압 40811497 · 요통 28192789 ·
마미증후군 34581849 · 대사증후군 19805654 · 페리틴 34028001, 41033542 · 하지불안 34732752 · 수면무호흡 42534659, 41820035
