---
name: hospital-research-korea
description: 국내 병원의 진료과, 전문센터, 검사, 예약 조건을 공식 페이지에서 확인해 등록한다.
---

# hospital-research-korea

공통 규칙(`skills/_common/RULES.md`)을 먼저 따른다.

## 목적

확인한 사실만으로 병원 정보를 쌓는다.

## 사용 조건

- 병원 정보가 없거나 오래됐을 때(공용 저장소 작업)

## 필요한 입력

- 병원 이름
- 확인할 항목

## 참고할 데이터

- `registry/hospitals.json`
- `docs/REGISTRY.md`

## 실행 순서

1. 공식 홈페이지 주소를 확인한다. 블로그나 예약 대행 사이트를 공식으로 보지 않는다.
2. 진료과, 센터·클리닉, 검사, 예약 방법, 의뢰서 안내 페이지를 직접 연다.
3. 페이지에 적힌 말을 그대로 옮기고 주소와 확인일을 적는다.
4. 직접 열었으면 `verified`와 `official_page_opened`, 검색 결과만 봤으면 `needs_check`와 `search_snippet`이다.
5. 확인하지 못한 항목은 `unknown`에 적는다.
6. `scripts/build_index.py`를 실행한다.

## 활용할 프로그램

- `scripts/build_index.py`

## 검증 규칙

- 장비가 있다는 소식 기사를 현재 검사 가능의 근거로 쓰지 않는다
- 분원과 본원을 섞지 않는다

## 오류 처리

- 사이트가 막히면 등록하지 않거나 `needs_check`로 두고 KNOWN_ISSUES.md에 적는다

## 출력 규격

병원 항목 JSON, 확인·미확인 항목 요약

## 완료 조건

- `verified`인 항목마다 연 페이지 주소와 날짜가 있음

## 사용 예시

> ○○병원에 정맥 클리닉이 있어?

공식 클리닉 목록을 직접 열어 확인하고 주소와 날짜를 남긴다.
