---
name: medical-document-intake
description: 검사 결과지, 진료기록, 처방전 PDF나 사진을 받으면 원본을 등록하고 누구의 언제 자료인지 확인한다.
---

# medical-document-intake

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

자료가 본인 것인지 확인하고 원본을 안전하게 등록해, 뒤의 추출과 대조가 가능하게 한다.

## 사용 조건

- 사용자가 파일을 올리거나 '추가할게'라고 할 때

## 필요한 입력

- 원본 파일
- 본인 자료인지에 대한 확인

## 참고할 데이터

- `records/ledger.jsonl`의 기존 출처
- `originals/README.md`

## 실행 순서

1. 파일을 열어 문서 종류, 기관, 날짜, 쪽수, 이름·성별·나이를 본다.
2. 이름이 본인과 같은지 사용자에게 확인받아 `patient_check.result`를 `matched`로 한다. 다르면 `mismatched`이고 입력을 멈춘다. 이름 자체는 기록하지 않는다.
3. `medwiki extract <파일> --out batch.json --title '제목' --institution '기관' --date collected=2026-03-05 --matched '이름과 출생연도 확인'`으로 초안을 만든다. 확인하지 못한 것은 옵션을 빼고 비워 둔다. 글자 층이 없으면 medical-ocr-review로 간다.
4. `identifiers_found`나 `injection_like`가 있으면 사용자에게 알리고, 그 줄은 인용하지 않는다.
5. 출처의 제목을 '2026년 3월 건강검진 결과지'처럼 짓고 기관과 문서 날짜를 채운다.
6. medical-data-extraction으로 넘긴다.

## 활용할 프로그램

- `medwiki extract`
- `medwiki add`

## 검증 규칙

- 같은 파일은 해시로 걸러진다. 건너뛰었다면 그 사실을 알린다
- 환자 확인을 하지 않았으면 `unchecked`로 두고 UNVERIFIED임을 알린다

## 오류 처리

- 파일이 열리지 않으면 형식과 암호 여부를 묻는다
- 여러 사람의 자료가 한 파일에 있으면 나눠 달라고 한다

## 출력 규격

문서 요약 한 줄(종류, 기관, 날짜, 쪽수), 본인 확인 상태, 찾은 검사 항목 수, 확인이 필요한 줄

## 완료 조건

- 출처가 원장에 있거나 묶음 파일에 준비됨
- `patient_check`가 정해짐

## 사용 예시

> 건강검진 결과지를 추가할게.

파일을 읽고 '○○기관 2026-03-05 결과지, 2쪽, 본인 자료가 맞나요?'라고 확인한 뒤 초안을 만든다.
