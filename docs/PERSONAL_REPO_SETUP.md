# 개인 저장소 만들기

한 사람에 저장소 하나다. 가족의 기록은 섞지 말고 따로 만든다.

## 가장 쉬운 방법: AI에게 부탁하기

GitHub에서 **Private**으로 빈 저장소를 만든 뒤, 두 저장소를 모두 볼 수 있는 Claude Code나 Codex에서 말한다.

> medical-wiki의 docs/PERSONAL_REPO_SETUP.md를 읽고, 이 비공개 저장소에 개인 의료기록 구조를 만들어 줘. 가명 ID는 person-a로 해 줘.

## 명령으로 하기

공용 저장소 폴더에서 실행한다.

```bash
python3 scripts/new_personal_repo.py --patient-id person-a --out ../my-record
```

- `--patient-id`: 영어 소문자, 숫자, 하이픈으로 된 가명. 이름을 쓰지 않는다.
- `--out`: 빈 폴더나 이미 받아 둔 개인 저장소 폴더. **이미 있는 파일은 덮어쓰지 않고** 없는 것만 만든다. 공용 저장소 안에는 만들 수 없고, 다른 환자의 저장소에도 만들지 않는다.
- `--wiki-repository 소유자/저장소`: 공용 저장소 주소. 생략하면 `git remote`에서 읽는다.

만들어지는 것: AI 지침(AGENTS·CLAUDE·GEMINI.md), Skill 사본, 도구 사본(`tools/medwiki`), 빈 원장, 폴더 구조, `.gitignore`, 검증용 Actions.

이어서 확인한다.

```bash
cd ../my-record && PYTHONPATH=tools python3 -m medwiki status
```

```bash
git add -A && git commit -m "개인 기록 구조 만들기"
```

커밋하기 전에 `git status`에 `originals/` 안의 결과지가 보이지 않는지 본다. 푸시하기 전에 GitHub에서 저장소가 **Private**인지 확인한다.

## 처음 할 일

기록의 당사자에게 동의를 받고 `patient.json`의 `consent`를 채운다. 비어 있으면 검증이 주의(WARNING)로 알린다. 쓰는 AI 서비스가 올린 자료를 얼마나 보관하는지도 먼저 확인한다.

> 처음 시작할게. 알레르기와 지금 먹는 약부터 하나씩 물어봐 줘.

## 결과지 넣기

> 이 결과지를 추가해 줘. 이전 결과와 비교해서 달라진 부분을 알려줘.

AI가 하는 일은 이렇다.

```bash
PYTHONPATH=tools python3 -m medwiki extract 결과지.pdf --title "건강검진 결과지" --institution "기관 이름" --date collected=2026-03-05 --matched "이름과 출생연도 확인" > batch.json
```

```bash
PYTHONPATH=tools python3 -m medwiki add --file batch.json --dry-run
```

문제가 없으면 `--dry-run`을 빼고 넣은 뒤 `validate`와 `wiki`를 실행한다. 자세한 형식은 [DATA_MODEL.md](DATA_MODEL.md)에 있다.

## 공용 지식 맞추기

```bash
PYTHONPATH=tools python3 -m medwiki knowledge sync
```

`patient.json`의 `medical_wiki.repository`와 `ref`(기본 `main`)에서 읽는다. 인터넷이 안 되면 `--from <공용 저장소 폴더>`로 받는다. 실패해도 기존 지식은 그대로 있고 "최신인지 모른다"고 알려 준다.

## A4 한 장 진료 자료

> 내일 심장내과 진료야. A4 한 장으로 만들어 줘.

```bash
PYTHONPATH=tools python3 -m medwiki report --purpose "일어설 때 어지럼의 원인 평가" --question "추가로 필요한 검사가 있는지"
```

`reports/`에 Markdown, HTML, PDF가 생긴다. 크로미움 계열 브라우저가 없으면 PDF는 만들지 못하므로 HTML을 열어 인쇄한다. 한 장을 넘으면 오래된 항목부터 줄이고 몇 건을 줄였는지 아래에 적는다.

## 도구를 새 판으로 바꾸기

공용 저장소를 새로 받은 뒤 그 폴더에서 실행한다.

```bash
python3 scripts/new_personal_repo.py --upgrade --out ../my-record
```

기록과 분석은 건드리지 않는다. 직접 고친 도구나 Skill은 남기고 목록을 알려 준다.

## 원본 파일

`originals/`는 Git에서 빠진다. 웹에서 돌아가는 AI의 작업 공간은 사라지므로 **원본은 따로 보관한다.** 원본이 없는 상태에서 검증하면 원문 대조가 UNVERIFIED로 나온다. 고장이 아니라 확인하지 못했다는 뜻이다.
