# 데이터와 용어의 이용 조건

"원문 확인"은 약관이나 고지를 직접 읽었다는 뜻이다. "검색으로만 확인"은 검색 결과를 본 것이므로 실제로 쓰기 전에 약관을 직접 읽어야 한다. 법률 자문이 아니다.

## 이 저장소에 들어 있는 것

| 자료 | 들어 있는 양 | 조건 |
|---|---|---|
| LOINC 코드와 명칭 | 검사 항목 12개 (`src/medwiki/data/tests.json`) | 아래 고지 필요 |
| 논문 문장 | 주장마다 한두 문장과 PMID | 확인에 필요한 짧은 인용. 저작권은 저자와 출판사에 있다. 초록 전문은 넣지 않는다 |
| PubMed 서지 정보 | 제목, 학술지, DOI, 출판 종류 | NLM 제공. NLM은 초록에 저작권이 있을 수 있다고 안내한다 |
| 병원·의료진 정보 | 공식 페이지에 공개된 사실 | 문장을 길게 옮기지 않고 주소를 남긴다 |
| 의료기기 정보 | 제조사 설명서에서 확인한 사실 요약(`registry/devices.json`) | 설명서는 각 제조사의 저작물. 원문을 싣지 않고 주소를 남긴다 |
| 합성 환자 | `tests/fixtures/` | 실제 인물과 무관 |

### LOINC 고지

This material contains content from LOINC® (http://loinc.org). LOINC is copyright © 1995-2025, Regenstrief Institute, Inc. and the Logical Observation Identifiers Names and Codes (LOINC) Committee and is available at no cost under the license at http://loinc.org/license.

코드와 명칭은 LOINC 2.83의 일부를 담은 dismech@800e4a3f에서 확인했다. LOINC 원본과 직접 대조하지는 않았다.

## 용어·표준의 검토

| 이름 | 이 저장소에서 | 이용 조건 | 확인 |
|---|---|---|---|
| FHIR | 쓰지 않음 | HL7이 관리하며 FHIR는 HL7의 상표다. 규격 본문의 라이선스는 확인하지 못함 | 검색으로만 |
| LOINC | 12개 사용 | 무료. 고지 필요. 일부 코드는 제3자 저작물이라 별도 조건 | 고지는 dismech NOTICE에서 확인, 약관 원문은 미확인 |
| SNOMED CT | 쓰지 않음 | 한국은 2020년 8월 회원국이 되었고 한국보건의료정보원이 국내 배포를 맡는다. 국내 이용에도 등록 절차가 필요할 수 있다 | 검색으로만 |
| ICD-10 / ICD-11 | 쓰지 않음 | WHO 저작물. 조건 확인 후 써야 한다 | 미확인 |
| KCD | 쓰지 않음 | 통계 당국이 고시하는 분류. 재배포 조건을 확인하지 못함 | 미확인 |
| UCUM | 단위 표기 방식만 | 표를 복사하지 않음. 자체 약관이 있다 | 미확인 |
| DICOM | 쓰지 않음 | NEMA 저작권. 영상 파일을 읽지 않으므로 쓸 일이 없음 | 검색으로만 |
| HPO | 식별자 2개를 조사에서 확인 | 자체 약관(출처와 판 표시 등) | 약관 원문 미확인 |
| RxNorm | 쓰지 않음 | 이름과 코드는 공공 영역이나 전체 파일은 무료 UMLS 이용 허가가 필요. 국내 약과 맞지 않음 | 검색으로만 |

## 쓰지 않기로 한 자료

- **RecoMédicales**(djibe/recommandations-medicales): 동의 없는 AI 도구 사용을 금지한다.
- **Vanderbilt 내과 핸드북**: 라이선스가 없다. 링크만 한다.
- **OpenStax 해부생리학**: CC BY-NC-SA 4.0이라 링크와 인용만 한다.
- 유료 진료 정보 서비스와 교과서: 내용을 옮기지 않는다.

## 이 저장소 자체

아직 라이선스를 정하지 않았다. 라이선스가 없는 공개 저장소는 다른 사람이 볼 수는 있어도 고쳐 쓰거나 다시 배포할 권리는 없다. 소유자가 정하면 `LICENSE` 파일을 더한다.
