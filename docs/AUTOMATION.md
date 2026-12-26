# 문헌 자동 수집

GitHub Actions가 PubMed에서 서지 정보를 모으고 철회를 확인한다. AI나 유료 API를 쓰지 않으므로 **내용을 읽거나 결론을 쓰지 않는다.** 읽는 일은 사람이나 AI가 [대기 목록](../literature/REVIEW_QUEUE.md)을 보고 따로 한다.

| 작업 | 때 | 하는 일 |
|---|---|---|
| `literature.yml` 연구 | 매주 월요일 | 주제별 새 체계적 고찰과 무작위 시험 |
| `literature.yml` 지침 | 매월 2일 | 새 진료지침과 합의문 |
| `literature.yml` 철회 | 매주 월요일 | 문서가 인용한 논문의 철회·정정·우려 표명, 인용문이 지금 초록에도 있는지 |

예약 작업은 **기본 브랜치(main)에 있는 파일로만** 실행된다. 저장소에 60일 동안 활동이 없으면 GitHub가 예약을 끌 수 있으니 Actions 탭에서 다시 켠다.

## 놓치거나 겹치지 않는 방법

- 주제마다 마지막 성공일을 `literature/state.json`에 적고, 다음에는 그날보다 사흘 앞부터 조회한다. 실패하면 날짜가 그대로라 다음 실행이 빠진 기간을 함께 가져온다.
- PMID로 중복을 뺀다. 이미 본 논문을 두 번 올리지 않는다.
- 한 주제에서 500건이 넘으면 조용히 자르지 않고 실패로 남긴다.

## 결과가 들어가는 곳

| 파일 | 내용 |
|---|---|
| `literature/articles/<연도>.json` | 제목, 학술지, 종류, DOI, 철회 여부. 초록은 저장하지 않는다 |
| `literature/review-queue.json` | 검토할 항목과 결정 |
| `literature/retractions.json` | 철회·정정이 확인된 PMID. 다음 `build_index.py`가 해당 주장에 `철회됨`을 붙인다 |

변경은 `automation/literature` 브랜치에 올리고 자동으로 병합하지 않는다. 사람이 보고 합친다.

## 손으로 실행하기

```bash
PYTHONPATH=src python3 -m medwiki literature collect --kind research
```

```bash
PYTHONPATH=src python3 -m medwiki literature retractions
```

## 연결하지 않은 곳

| 소스 | 이유 |
|---|---|
| Europe PMC, PMC | PubMed와 많이 겹친다. 본문 대조가 필요해지면 다음 후보다 |
| Cochrane | 체계적 고찰의 서지는 PubMed로 들어온다. 본문은 구독이 필요할 수 있다 |
| Crossref, OpenAlex | 철회 확인을 한 번 더 하는 데 쓸 수 있다. 지금은 PubMed 표시만 본다 |
| ClinicalTrials.gov | 진행 중인 시험은 진료 준비에 바로 쓰이지 않는다 |
| 학회 누리집, 임상진료지침정보센터 | 정해진 API를 확인하지 못했다. 국내 지침은 사람이 확인해야 한다 |

## 알아 둘 한계

- 검색식의 `humans[mh]`와 MeSH는 색인이 끝난 논문만 잡는다. 아주 최근 논문은 몇 주 늦게 들어온다.
- 문서와 논문의 연결은 단어가 겹치는지로 정한다. 관계없는 것이 섞인다.
- PubMed에 철회 표시가 늦게 붙으면 그만큼 늦게 안다.
