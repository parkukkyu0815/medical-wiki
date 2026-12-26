# 지식 문서 쓰는 법

## 고치는 순서

1. `knowledge/src/<분야>/<id>.yaml`을 고친다. `dist/`와 `knowledge/wiki/`는 자동 생성이므로 손대지 않는다.
2. 근거 문장을 원문과 대조한다.

```bash
python3 scripts/verify_quotes.py --cache <원문 폴더> --cache-label <출처@커밋>
```

3. 다시 만들고 검사한다.

```bash
python3 scripts/build_index.py
```

```bash
python3 -m pytest -n auto
```

## 형식

```yaml
id: iron-deficiency            # 영어 소문자와 하이픈
title: 철 결핍과 철결핍빈혈
title_en: Iron deficiency
kind: disease                  # disease, symptom, test, device, basic, concept
domain: 혈액
terms: [빈혈, IDA]              # 같은 말과 약어
symptoms: [피로, 어지럼]         # src/medwiki/data/symptoms.json에 있는 이름만
test_keys: [ferritin]          # src/medwiki/data/tests.json의 key
specialties: [{dept: 혈액내과, focus: 빈혈}]   # 첫 줄이 가장 관련 깊은 과
version: 1                     # 내용을 바꾸면 올린다
last_checked: 2026-12-26
related: [restless-legs-syndrome]
sections:
  검사 결과 해석:
    - t: 우리말 주장 한 문장
      p: "34028001"            # PMID
      q: "원문에 글자 그대로 있는 문장 (25자 이상)"
      l: systematic_review     # 연구 종류
    - 근거를 찾지 못한 문장은 이렇게 글만 쓴다. 자동으로 '미확인'이 붙는다.
```

## 규칙

- **주장은 인용문보다 세지 않게 쓴다.** 인용문에 없는 숫자나 "반드시"를 넣지 않는다.
- 초록이나 본문을 직접 읽고 쓴다. 제목이나 검색 결과로 쓰지 않는다.
- 근거가 엇갈리면 양쪽을 다 쓴다. 최신 논문 한 편으로 지침을 덮지 않는다.
- 책이나 유료 논문의 문단을 옮기지 않는다. 확인에 필요한 한두 문장만 인용한다.
- 특정인을 떠올리게 하는 증상 조합으로 문서를 만들지 않는다.
- 응급 신호는 근거 문장이 없어도 빼지 않는다. 미확인 표시로 남긴다.

## 검토 상태

| 값 | 뜻 | 정하는 방법 |
|---|---|---|
| `draft` 초안 | 근거 문장이 2개 미만이거나 대조하지 못한 인용이 있음 | 자동. 개인 저장소가 기본으로 받지 않는다 |
| `source_checked` 근거 문장 대조됨 | 인용문이 원문에 있음 | 자동 |
| `human_reviewed` 사람 검토 | 의료진이 내용을 읽고 확인함 | `reviewer`에 자격과 날짜를 적고 `review_status: human_reviewed`. **지금 이 상태인 문서는 없다** |

주장 하나하나에는 `확인됨`, `미확인`, `철회됨`이 붙는다.

## 분야를 넓힐 때

[knowledge/TAXONOMY.md](../knowledge/TAXONOMY.md)에서 빈 분야를 고른다. 문서 수를 채우려고 근거 없는 문장을 늘리지 않는다.
