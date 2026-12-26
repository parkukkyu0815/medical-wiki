# medical-wiki

근거 문장을 붙인 의학 지식과, 개인 건강 기록을 정리해 진료를 준비하는 도구입니다. 서버나 유료 API 없이 Git과 Python 표준 라이브러리로 돌아가고, ChatGPT·Claude·Gemini 가운데 무엇을 써도 이어서 쓸 수 있습니다.

> 이 저장소는 진단이나 처방을 하지 않습니다. 갑자기 심하게 아프면 119에 전화하세요.
> 의학 문서는 논문 문장과 대조했지만 **의료진이 검토하지 않았습니다.**

## 처음이라면

| 하고 싶은 일 | 볼 곳 |
|---|---|
| 말로 부탁하며 쓰기 | [START_HERE.md](START_HERE.md) |
| 내 기록 저장소 만들기(비공개) | [docs/PERSONAL_REPO_SETUP.md](docs/PERSONAL_REPO_SETUP.md) |
| 의학 지식 찾아보기 | [knowledge/wiki/index.md](knowledge/wiki/index.md) |
| 어떤 자료가 나오는지 보기 | [examples/](examples/README.md) (합성 환자) |

## 무엇이 다른가

- **추측을 사실로 저장하지 않습니다.** 검사 숫자는 원본의 글자와 대조하고, 원본이 없으면 통과가 아니라 "확인하지 못함"으로 남깁니다.
- **기록을 지우지 않습니다.** 잘못 넣은 것은 정정 이력을 남기며 바꿉니다.
- **재지 않은 것을 정상으로 치지 않습니다.** 진단 기준은 참·거짓·미측정으로 평가하고, 이 성질을 Lean 4와 Z3로 증명합니다.
- **개인 기록과 공용 지식을 나눕니다.** 개인 저장소는 공용 지식을 읽기만 합니다.

## 문서

[쉬운 설명서](docs/USER_GUIDE.md) · [여러 AI로 이어 쓰기](docs/CROSS_MODEL.md) · [보안과 개인정보](docs/SECURITY_PRIVACY.md) · [검증 방법](docs/VERIFICATION.md) · [시험 결과](docs/TEST_REPORT.md) · [설계](docs/ARCHITECTURE_DECISIONS.md) · [폴더 안내](MANIFEST.md) · [알려진 문제](KNOWN_ISSUES.md) · [선행 조사](docs/RESEARCH.md) · [제3자](THIRD_PARTY.md) · [데이터 조건](DATA_LICENSES.md)
