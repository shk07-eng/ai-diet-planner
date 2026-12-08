# AI Diet Planner

식사 기록과 실제 음식 영양성분 데이터를 바탕으로 아침·점심·저녁 식단을 추천하는 FastAPI 서비스입니다. ChatKHU LLM을 사용하고, 호출할 수 없을 때는 규칙 기반 Fallback을 사용합니다.

- GitHub: https://github.com/shk07-eng/ai-diet-planner
- Docker Hub: https://hub.docker.com/r/ksh07/ai-diet-planner
- 운영 화면: http://127.0.0.1:8002/
- 확인된 음식 데이터: 47,030개

## 프로젝트 목적과 기능

음식 검색, 날짜별 식사 기록과 영양 합계, 하루/남은 끼니 식단 추천을 제공합니다. 일반 음식, 주식·단백질·채소·반찬·국 역할을 우선하며 과자·건강보조식품·부적절한 원재료는 일반 추천에서 제외합니다. seed 기반 다양성, 이전 추천 회피, 실제 DB 영양성분 재계산을 지원합니다.

화면 캡처는 저장소에 존재하지 않으므로 다음 위치를 제출용 placeholder로 사용합니다.

```text
docs/screenshots/diet-planner-home.png
docs/screenshots/diet-planner-recommendation.png
docs/screenshots/github-actions-deploy.png
```

## 기술 스택과 구조

Python 3.12, FastAPI, Uvicorn, SQLite, HTML/CSS/JavaScript, ChatKHU LLM, Docker, GitHub Actions, Docker Hub, Windows Self-hosted Runner를 사용합니다. 테스트는 pytest, TestClient, 임시 SQLite DB, fake LLM으로 수행합니다.

```mermaid
flowchart LR
 Browser[Browser] --> API[FastAPI]
 API --> Static[static/diet]
 API --> Food[FoodRepository]
 API --> Meal[MealRepository]
 Food --> FoodDB[(foods.db)]
 Meal --> MealDB[(meals.db)]
 API --> Planner[Meal Planner]
 Planner --> LLM[ChatKHU]
 Planner --> Fallback[Rule Fallback]
 LLM --> Validate[Server validation]
 Fallback --> Validate
```

```text
app/diet.py              # 영양 계산·일일 합산
app/meal_planner.py      # 후보·역할·조합·Fallback
app/daily_meal_llm.py   # 하루 LLM prompt·검증·재시도
app/llm.py, chatkhu.py  # LLM 경계와 HTTP 호출
app/diet_api.py          # FastAPI API
app/diet_main.py         # create_app factory·웹 연결
app/food_repository.py   # 음식 SQLite
app/meal_repository.py   # 식사 SQLite
static/diet/             # 사용자 웹 화면
scripts/                 # CSV/XLSX import
tests/                   # 단위·API·LLM·웹·배포 테스트
Dockerfile
AGENTS.md
```

## 로컬 설치와 실행

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:DIET_FOOD_DB = (Resolve-Path .\data\foods.db).Path
$env:DIET_MEAL_DB = (Resolve-Path .\data\meals.db).Path
python -m uvicorn app.diet_main:create_app --factory --host 127.0.0.1 --port 8000
```

원본 DB는 저장소에 포함하지 않습니다. 사용 권한이 있는 음식 영양성분 CSV/XLSX를 별도로 준비한 뒤 실제 스크립트를 실행합니다.

```powershell
python scripts/import_foods.py --csv .\data\raw\foods.csv --db .\data\foods.db
python scripts/import_general_foods.py --xlsx .\data\raw\foods.xlsx --db .\data\foods.db
```

원본의 라이선스와 출처는 데이터 제공 문서로 보관해야 합니다.

## Docker

```powershell
docker build -t ai-diet-planner:local .
docker volume create ai-diet-planner-data
docker run -d --name ai-diet-planner -p 8002:8000 -v ai-diet-planner-data:/app/data -e APP_VERSION=local ai-diet-planner:local
```

컨테이너 내부 포트는 8000, 운영 호스트 포트는 8002, 운영 Volume은 `ai-diet-planner-data`입니다. DB 경로는 `/app/data/foods.db`, `/app/data/meals.db`입니다. Volume을 삭제하지 않고 컨테이너를 재생성하면 음식 DB와 식사 기록이 유지됩니다.

## ChatKHU 설정과 Fallback

실제 Secret은 소스, README, Dockerfile, 로그에 쓰지 않습니다.

```powershell
$env:FACTCHAT_API_KEY = '<your-api-key>'
$env:FACTCHAT_MODEL = '<approved-model-name>'
```

GitHub Actions에서는 Secret/Variable을 실행 시 주입합니다. API Key가 없으면 ChatKHU를 호출하지 않고 Fallback을 사용하며, 확인 결과 `LLM calls: 0`, `fallbacks: 1`입니다.

## 주요 API

| Method | Path | 설명 |
|---|---|---|
| GET | `/` | 웹 화면 |
| GET | `/api/health` | DB readiness·음식 수 |
| GET | `/api/version` | APP_VERSION 또는 development |
| GET | `/api/diet/foods?q=&limit=50` | 음식 검색 |
| POST | `/api/diet/meals` | 식사 기록 저장 |
| GET | `/api/diet/meals?date=YYYY-MM-DD` | 날짜 기록 조회 |
| DELETE | `/api/diet/meals/{meal_id}` | 기록 삭제 |
| GET | `/api/diet/summary?date=YYYY-MM-DD` | 영양 합계 |
| POST | `/api/diet/recommend` | 개별 추천 |
| POST | `/api/diet/plan` | 하루/남은 끼니 추천 |

영양성분은 100g 기준값에 grams를 비례시켜 서버에서 계산합니다. LLM의 food ID, JSON, grams, 중복, 끼니 구조와 칼로리를 검증합니다.

## TDD와 LLM 정책

`AGENTS.md`의 RED → GREEN → REFACTOR 원칙을 적용했습니다. 실패 테스트 작성, 원인 확인, 최소 구현, 전체 pytest 순서로 진행했고 기존 테스트 기대값을 임의로 변경하지 않았습니다.

LLM 응답은 신뢰하지 않는 외부 입력입니다. 잘못된 응답은 최대 1회 재시도하며 한 요청의 LLM 호출은 최대 2회입니다. 실패하면 Fallback을 실행하고 실제로 구분 가능한 오류 유형만 metrics에 기록합니다.

## CI/CD

```mermaid
flowchart LR
 Trigger[Push or Pull Request] --> Test[test: Ubuntu Python 3.12 pytest]
 Test -->|success| Build[build: Docker Buildx + Smoke Test]
 Test -->|failure| BSkip[build skipped]
 Build -->|main push| Push[Docker Hub SHA/latest]
 Build -->|failure| DSkip[deploy skipped]
 Push --> Deploy[deploy: Windows diet-planner runner]
 Deploy --> Candidate[Candidate health/version]
 Candidate --> Switch[Production switch / rollback]
```

단일 workflow는 `.github/workflows/ai-diet-planner.yml`입니다. PR/feature branch는 test와 build만, main push는 성공 시 Push와 Deploy를 실행합니다. Smoke Test 성공 전에는 Push하지 않으며 정확한 `github.sha` 이미지를 배포합니다. 의도적인 pytest 실패에서 build/deploy 차단을 확인했고, 복구 후 자동 배포 성공을 확인했습니다.

Health Check는 `/api/health`와 Docker HEALTHCHECK를 사용합니다. deploy 전·운영 전환 직전에 PowerShell `Invoke-RestMethod`로 main SHA를 검증하고, 후보 컨테이너를 확인한 뒤 전환합니다. 실패 시 이전 컨테이너 복구를 시도합니다. 모든 stop/rename 실패 조합을 운영에서 재현한 것은 아닙니다.

운영 Volume은 `ai-diet-planner-data`이며 후보 검증은 별도 Volume을 사용합니다. 운영 DB는 read-only로 SQLite Backup API를 통해 후보 DB에 복제합니다. 재배포 후 기존 식사 기록 유지가 확인되었습니다.

## 리뷰, 보안 및 알려진 한계

`AGENTS.md`를 기준으로 Correctness, Security, Deployment 독립 Subagent 3개를 실행했습니다. Correctness가 발견한 grams Boolean/NaN/Infinity 문제는 RED 커밋 `d288808`, GREEN 커밋 `71839ce`로 수정했습니다. Security 리뷰는 사용자 인증·소유권, 검색 부하, Docker Secret 노출 가능성, HTTP timeout을 개선 과제로 지적했습니다. Deployment 리뷰는 stop/rename rollback 공백과 강제 종료 시 후보 Volume 잔여 가능성을 지적했습니다.

API Key·Docker 인증정보는 환경변수/GitHub Secrets로 관리하며, `.gitignore`/`.dockerignore`로 환경파일·DB·원본 데이터·키를 제외합니다. SQL 값은 parameterized query를 사용합니다. 사용자 인증 및 식사 기록 소유권은 아직 미구현이므로 외부 공개 전 보완해야 합니다. Docker daemon 권한자에게 환경변수가 보일 수 있어 전용 runner와 최소 권한이 필요합니다. ChatKHU timeout, version/root 추가 재시도, 강제 종료 runner 정리는 추가 과제입니다.

## 전체 테스트

```powershell
$testTemp = Join-Path $env:TEMP ("diet-test-" + [guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe -m pytest -q --basetemp="$testTemp"
```

최종 결과:

```text
291 passed, 1 warning in 2.60s
```

최종 기능 수정 커밋은 `71839ce`이며 해당 버전의 Health Check와 Git SHA 일치를 확인했습니다. Pull Request #1은 병합 완료 상태입니다.

## 참고

이 문서는 현재 `app.diet_main:create_app`, Dockerfile, 단일 GitHub Actions workflow와 테스트를 기준으로 작성되었습니다. 실제 운영 주소와 Docker Hub image는 실행 환경과 권한에 따라 달라질 수 있습니다.

