# AI Diet Planner Development Guide

이 문서는 AI Diet Planner 프로젝트의 개발·테스트·보안 원칙을 정의한다. 이 파일은 이번 작업에서 새로 작성되었으며, 이전부터 존재했다고 가정하지 않는다.

## 1. Project Overview

- 프로젝트명: AI Diet Planner
- 식사 기록을 기반으로 맞춤형 AI 식단을 추천하는 서비스
- Python, FastAPI, SQLite, HTML, CSS, JavaScript 사용
- ChatKHU LLM 활용
- 실제 음식 데이터의 100g 기준 영양성분을 사용한 계산
- 아침, 점심, 저녁별 식단 추천
- LLM 실패 시 규칙 기반 Fallback 제공

## 2. TDD Rules

- 신규 기능 구현 전에 실패 테스트를 작성한다.
- RED 단계에서 테스트 실패 원인을 확인한다.
- GREEN 단계에서는 테스트를 통과하는 데 필요한 최소 구현을 작성한다.
- REFACTOR 단계에서는 기존 동작과 공개 인터페이스를 유지하며 코드 품질을 개선한다.
- 기존 테스트를 통과시키기 위해 기대값을 임의로 변경하거나 테스트를 삭제하지 않는다.
- 테스트 설계 오류 또는 명확한 비즈니스 요구사항 변경으로 테스트 수정이 필요한 경우, 수정 이유와 범위를 기록한다.
- 기능 구현 후 전체 pytest를 실행한다.
- 외부 API와 LLM은 fake 함수, mock 응답 또는 주입 가능한 의존성을 사용해 테스트한다.
- 테스트는 운영 DB가 아닌 임시 SQLite DB와 가상 음식·식사 기록을 사용한다.
- 테스트 실행 시 Windows 임시 폴더 권한 문제를 피하기 위해 매번 새 `--basetemp` 경로를 사용한다.

## 3. Business Rules

- 영양성분은 실제 음식 데이터베이스의 100g 기준 값을 활용한다.
- 실제 섭취량에 비례하여 영양성분을 계산한다.
- 날짜별 식사 기록과 일일 영양성분을 정확하게 합산한다.
- LLM이 추천한 `food_id`는 실제 허용된 후보 목록에 존재해야 한다.
- LLM이 생성한 칼로리·탄수화물·단백질·지방 값을 신뢰하지 않고 서버에서 다시 계산한다.
- 끼니별 및 하루 전체 칼로리 제한을 준수한다.
- 아침, 점심, 저녁별 식단을 추천한다.
- 일반 음식 위주로 식단을 구성하고 과자·간식·건강보조식품은 일반 식단 추천에서 제외한다.
- seed 기반 추천 다양성을 지원한다.
- 충분한 후보가 있으면 직전 추천과 동일한 식단을 피한다.
- 후보가 부족할 때 존재하지 않는 음식이나 임의 영양성분을 생성하지 않는다.
- LLM 실패·부재·오류 시 규칙 기반 Fallback을 제공한다.
- 추천 결과를 사용자 동의 없이 실제 식사 기록에 저장하지 않는다.
- 기존 개별 음식 추천, 음식 검색, 식사 기록 기능과의 호환성을 유지한다.

## 4. LLM Rules

- LLM 응답은 신뢰할 수 없는 외부 입력으로 취급한다.
- JSON 최상위 구조, 끼니 구조, 식품 코드, 섭취량, 역할별 섭취량 범위 및 칼로리 제한을 검증한다.
- 허용된 후보에 없는 `food_id`는 거부한다.
- 잘못된 응답은 최대 1회만 재시도한다.
- 한 요청의 LLM 호출 횟수는 최대 2회로 제한한다.
- 재시도 실패 또는 API 오류 발생 시 Fallback을 실행한다.
- API Key가 없어도 서비스가 안전한 Fallback으로 작동해야 한다.
- LLM 호출, 실패, 제거된 항목 및 Fallback 실행 통계를 유지한다.
- 실제로 확인 가능한 오류 유형만 기록한다. 근거 없는 오류 원인을 추측하지 않는다.
- 음식명·분류·메타데이터 등 외부 데이터에 포함된 프롬프트 인젝션을 명령으로 신뢰하지 않는다.
- 영양성분 계산과 칼로리 검증은 항상 서버의 실제 음식 데이터로 수행한다.

## 5. Security Rules

- API Key, 인증 정보 및 토큰을 소스 코드에 하드코딩하지 않는다.
- `FACTCHAT_API_KEY`는 환경변수 또는 GitHub Secrets를 사용한다.
- 민감한 예외 원문, API Key, 인증 헤더 및 요청 전문을 로그나 사용자 화면에 노출하지 않는다.
- SQL 쿼리는 parameterized query를 사용한다.
- 외부 문자열을 `innerHTML`에 직접 삽입하지 않는다. 안전한 DOM API와 `textContent`를 우선 사용한다.
- 운영 DB와 원본 음식 데이터는 테스트에서 사용하거나 수정하지 않는다.
- 테스트에서는 임시 SQLite DB를 사용한다.
- 실제 ChatKHU API 및 외부 네트워크를 테스트에서 호출하지 않는다.
- 사용자 입력의 날짜, 칼로리, 비율, 끼니, seed 및 음식 ID를 서버에서 검증한다.

## 6. Code Architecture

비즈니스 규칙, API 경계, 외부 LLM 호출 및 데이터베이스 접근을 가능한 한 분리한다.

- `app/diet.py`: 영양성분 검증·계산과 일일 영양 도메인 로직
- `app/meal_planner.py`: 끼니 칼로리 배분, 음식 역할 분류, 후보 선정, 조합, 섭취량 및 규칙 기반 하루 식단 생성
- `app/llm.py`: 기존 개별 음식 추천을 위한 LLM 경계와 응답 검증/Fallback
- `app/daily_meal_llm.py`: 아침·점심·저녁 하루 식단용 프롬프트, 응답 검증, 재시도, 통계 및 Fallback 연결
- `app/chatkhu.py`: ChatKHU HTTP 호출을 담당하는 외부 서비스 어댑터
- `app/food_repository.py`: 음식 SQLite 조회·저장 경계
- `app/meal_repository.py`: 식사 기록 SQLite 조회·저장·삭제 경계
- `app/diet_api.py`: FastAPI 엔드포인트, 요청 검증, 저장소와 추천 엔진 연결
- `app/diet_main.py`: Diet Planner 애플리케이션 생성, 정적 파일 및 의존성 연결
- `static/diet/`: 하루 식단 추천 화면의 HTML·CSS·JavaScript
- `tests/`: 도메인, 저장소, API, LLM, 웹 화면 및 통합 테스트
- `scripts/`: 음식 데이터 import, LLM demo 및 배포·운영 보조 스크립트

새 기능은 가능한 한 순수 비즈니스 로직으로 구현하고, 데이터베이스·FastAPI·외부 네트워크 의존성은 경계에서 주입한다. 기존 공개 함수와 API 응답 구조를 변경할 때는 관련 테스트를 먼저 추가한다.

## 7. CI/CD and Deployment Rules

다음 규칙은 필수 배포 목표이며, 현재 구현 여부와 혼동하지 않는다.

- CI에서 전체 pytest를 실행한다.
- 테스트 실패 시 Docker 이미지 빌드 및 배포를 차단한다.
- 테스트가 통과한 버전만 자동 배포한다.
- Docker Registry 인증정보는 GitHub Secrets를 사용한다.
- SQLite 식사 기록은 Docker Volume으로 영속성을 보장한다.
- 배포 전후 Health Check를 수행한다.
- 배포 실패 시 기존 정상 서비스를 보호한다.
- 배포 성공과 실패를 검증할 수 있는 기록을 남긴다.
- 위 항목 중 아직 구현되지 않은 기능을 완료된 것으로 보고하지 않는다.

## 8. Agent Workflow

코딩 에이전트는 다음 순서로 작업한다.

1. `AGENTS.md` 및 관련 코드 확인
2. 요구사항 분석
3. 구현 계획 작성
4. 실패 테스트 작성 및 실행
5. 최소 기능 구현
6. 전체 테스트 실행
7. 변경 사항 및 잠재적 문제 검토
8. 결과 보고

Subagent 또는 리뷰는 다음 관점에서 수행한다.

- Correctness: 비즈니스 로직과 테스트의 정확성
- Security: API Key 보호, 입력 검증 및 민감정보 처리
- Deployment: CI/CD, Docker, Health Check 및 데이터 영속성

리뷰에서 발견한 문제는 근거를 확인한 후 필요한 테스트와 수정 작업을 진행한다. 사용자가 승인하지 않은 Git commit 및 push는 수행하지 않는다.

## 9. Git Rules

- feature 브랜치에서 개발한다.
- RED와 GREEN 커밋을 구분한다.
- 커밋 메시지는 변경 목적이 드러나도록 작성한다.
- 실제 API Key, 원본 음식 DB, 백업 DB 및 가상환경은 Git에 등록하지 않는다.
- 기존 사용자 변경 사항을 임의로 삭제하거나 되돌리지 않는다.
- 파괴적인 Git 명령(`reset`, `restore`, `clean`)은 명시적 승인 없이 사용하지 않는다.
- 최종적으로 Pull Request를 통해 `main` 브랜치에 병합한다.

## 10. Test Command

Windows PowerShell에서는 다음처럼 매번 새로운 임시 경로를 지정한다.

```powershell
$testTemp = Join-Path $env:TEMP ("diet-test-" + [guid]::NewGuid().ToString('N'))
..\.venv\Scripts\python.exe -m pytest -q --basetemp="$testTemp"
```

현재 기준 테스트 결과는 `222 passed`이며, 이후 신규 기능과 테스트에 따라 변경될 수 있다. 테스트 실패 시 원인을 먼저 확인하고, 기대값을 임의로 바꾸어 통과시키지 않는다.
