# 제3자 프로젝트

이 저장소에 **다른 프로젝트의 코드를 복사해 넣은 것은 없다.** 생각과 방법을 참고했고, 실행에 쓰는 도구는 각자 설치한다. 무엇을 참고했고 무엇을 쓰지 않았는지는 [docs/RESEARCH.md](docs/RESEARCH.md)에 있다.

## 방법을 참고한 프로젝트

| 프로젝트 | 확인한 커밋 | 라이선스 | 참고한 것 |
|---|---|---|---|
| monarch-initiative/dismech | 800e4a3f | BSD-3-Clause | 근거 문장 대조 방식. 원문 캐시를 대조에 사용(복제하지 않음) |
| JOY-SWang/health-timeline | c1bcd447 | MIT | 추가 전용 사건과 정정 |
| gtr36/personal-health-graph | b670257d | MIT | 이중 대조와 읽을 수 없음 표시 |
| SamurAIGPT/llm-wiki-agent | a9aaea1c | MIT | AI별 진입 파일 |
| google-deepmind/science-skills | 370f8f33 | Apache-2.0 | Skill 구조 |
| cqframework/clinical_quality_language | 1035ab24 | Apache-2.0 | 3값 논리 평가 원칙 |
| dariaminsky/ai-patient-toolkit | 490b5876 | CC BY 4.0 / MIT | 출처 표기 |

## 실행할 때 쓰는 도구

| 도구 | 필요한 때 | 라이선스 |
|---|---|---|
| Python 3.11 이상 표준 라이브러리 | 항상 | PSF |
| PyYAML | 공용 저장소의 지식 빌드 | MIT |
| pytest, pytest-cov, pytest-xdist, jsonschema | 시험 | MIT |
| Hypothesis | 시험 | MPL-2.0 |
| z3-solver | `medwiki prove`, 시험 | MIT |
| Lean 4 | 형식 증명 | Apache-2.0 |
| poppler `pdftotext`, Tesseract, Chromium | 있으면 사용(PDF 글자, 사진 글자, PDF 만들기) | GPL, Apache-2.0, BSD 계열 |

외부 프로그램은 별도 프로세스로 부르기만 하고 함께 배포하지 않는다.
