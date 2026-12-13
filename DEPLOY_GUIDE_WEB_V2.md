# 🚀 필로로그 AI — 상용 웹 클라우드 배포 가이드 (`Next.js + FastAPI + Cloud Run 서울 + Vercel + Keep-Alive`)

이 문서는 필로로그 AI의 **최신 상용 웹 아키텍처(옵션 B)**를 실제 클라우드 환경에 배포·유지관리하는 **실전 검증 가이드**입니다.

> [!NOTE]
> **문서 구분 안내**
> - **현재 문서 (`DEPLOY_GUIDE_WEB_V2.md`)**: **Next.js(Vercel) + FastAPI(Google Cloud Run 서울) + Supabase + Keep-Alive** 배포 가이드
> - **신규 웹 아키텍처 개요**: [README_WEB_V2.md](./README_WEB_V2.md)
> - **기존 Streamlit Cloud 배포 가이드 (보존)**: [DEPLOY_GUIDE.md](./DEPLOY_GUIDE.md)

---

## 배포 전체 흐름 요약

1. **Supabase PostgreSQL (서울)** — 11개 테이블 & RLS 기반 영구 DB 준비
2. **GitHub Actions Keep-Alive** — 3일마다 자동 핑으로 Supabase 7일 일시중지 방지 (`0원`)
3. **Google Cloud Run (서울 `asia-northeast3`)** — 루트 `/Dockerfile`로 FastAPI 백엔드 배포
4. **Vercel (Hobby 무료)** — `frontend/` 폴더를 Next.js로 배포 및 깔끔한 도메인 연결
5. **로컬 Windows 실행 & 트러블슈팅** — 개발·테스트용 실행 및 실전 오류 해결

---

## 1단계. Supabase 클라우드 DB 확인 (서울 리전)

기존 Streamlit 버전과 **동일한 Supabase 프로젝트**를 그대로 사용합니다.

1. [Supabase](https://supabase.com) 프로젝트(`Northeast Asia (Seoul)`) → 상단 **Connect** → **Transaction pooler (포트 `6543`)** URI를 복사합니다.
   ```text
   postgresql://postgres.<프로젝트ID>:<비밀번호>@aws-1-ap-northeast-2.pooler.supabase.com:6543/postgres
   ```
2. 백엔드(`db.py`)는 최초 실행 시 11개 테이블과 **전 테이블 RLS(Row Level Security)**, `psycopg_pool` 커넥션 풀을 자동으로 초기화합니다.
3. **보안 주의**: `DATABASE_URL`과 비밀번호는 코드나 문서에 직접 쓰지 말고, 반드시 각 플랫폼의 **환경 변수(Secrets)**에만 등록하세요.

---

## 2단계. Supabase 7일 자동 일시중지 방지 (`Keep-Alive`, 비용 0원)

저장소에 이미 `.github/workflows/supabase_keepalive.yml`과 `scripts/keepalive.py`가 포함되어 있습니다.

1. GitHub 저장소(`whiteVR/philologue-ai`) → **Settings** → **Secrets and variables** → **Actions** → **New repository secret** 클릭
2. 아래 Secret을 등록합니다:
   - **`DATABASE_URL`** *(필수)*: 1단계에서 복사한 Supabase Transaction Pooler URI
   - **`BACKEND_HEALTH_URL`** *(권장)*: 3단계 백엔드 배포 후 발급된 `https://<Cloud-Run-URL>/api/health`
3. 상단 **Actions** 탭 → **Supabase Keep-Alive (Prevent 7-Day Auto-Pause)** → **Run workflow** 실행
4. 약 15초 내 **초록색 체크(성공)**가 뜨면 완료! 이후 **3일마다 한국시간 오전 9시(`cron: "0 0 */3 * *"`)** 자동 실행되어 Supabase가 영구적으로 일시중지되지 않습니다.

---

## 3단계. FastAPI 백엔드 배포 (Google Cloud Run · 서울 `asia-northeast3`)

### 3-1. 서비스 생성 및 GitHub 연결
1. [Google Cloud Console](https://console.cloud.google.com) → **Cloud Run** → **서비스 만들기**
2. **GitHub에서 지속적 배포** 선택 → **Cloud Build로 설정** 클릭
   - 저장소: `whiteVR/philologue-ai` (브랜치: `^main$`)
   - 빌드 유형: **Dockerfile**
   - 소스 위치: **`/Dockerfile`** *(반드시 루트 `/Dockerfile` 지정! 아래 주의사항 참고)*

> [!IMPORTANT]
> **소스 위치는 반드시 루트 `/Dockerfile`을 사용하세요!**  
> `/backend/Dockerfile`로 지정하면 Cloud Run이 빌드 컨텍스트를 `backend/` 폴더로 제한해 루트의 `config.py`, `db.py` 등을 복사하지 못하고 `COPY failed` 오류가 발생합니다. 저장소 최상단에 준비된 `/Dockerfile`을 사용하면 한 번에 정상 빌드됩니다.

### 3-2. 리전 · 요금 · 컨테이너 설정
- **서비스 이름**: `philologue-ai`
- **리전**: **`asia-northeast3 (서울)`** *(Supabase 서울과 최단 거리)*
- **인증**: **공개 액세스 허용** *(브라우저 프런트엔드에서 API 호출 허용)*
- **결제**: **요청 기반** *(미사용 시 과금 0원)*
- **확장**: 최소 인스턴스 **`0`**, 최대 인스턴스 **`3`**
- **컨테이너 포트**: **`8080`**

### 3-3. 환경 변수 등록 (`컨테이너 → 변수 및 보안 비밀`)
| 변수 이름 | 설정 값 예시 | 설명 |
| :--- | :--- | :--- |
| `DATABASE_URL` | `postgresql://postgres....:6543/postgres` | Supabase Transaction Pooler URI |
| `GEMINI_API_KEY` | `AIza...` | Google AI Studio API 키 |
| `GEMINI_MODEL` | `gemini-flash-lite-latest` | 기본 Gemini 모델명 |
| `PHILOLOGUE_TEACHER_CODE` | *(교사 전용 비밀번호)* | 교사·연구자 회원가입 초대 코드 |
| `CORS_ORIGIN_REGEX` | `https://.*\.vercel\.app` | Vercel 도메인 CORS 허용 정규식 |

### 3-4. 배포 확인
- 생성 완료 후 상단에 표시되는 서비스 URL 뒤에 `/api/health`를 붙여 브라우저에서 확인합니다.
  - 예시: `https://philologue-ai-1096492542964.asia-northeast3.run.app/api/health`
  - 정상 응답:
    ```json
    {"status": "ok", "db_backend": "postgres", "db_ok": true, "schema_version": 5}
    ```
- 확인된 URL을 **2단계 GitHub Secret `BACKEND_HEALTH_URL`**에도 등록해 두세요.

---

## 4단계. Next.js 프런트엔드 배포 (Vercel · 무료, 슬립 0초)

### 4-1. 프로젝트 가져오기 및 배포
1. [Vercel](https://vercel.com) 로그인 → **Add New… → Project** → `whiteVR/philologue-ai` 선택
2. **Root Directory**: **Edit** 클릭 → **`frontend`** 선택 *(필수)*
3. **Framework Preset**: `Next.js` 자동 인식 확인
4. **Environment Variables**에 아래 1개 변수 추가:
   - Key: **`NEXT_PUBLIC_API_BASE`**
   - Value: `https://philologue-ai-1096492542964.asia-northeast3.run.app` *(끝에 `/` 없이 입력)*
5. **Deploy** 클릭 → 약 1분 후 배포 완료!

> [!TIP]
> 배포 후 Vercel 대시보드에 `New repository detected (FastAPI)` 배너가 하나 더 뜰 수 있습니다. FastAPI 백엔드는 이미 Google Cloud Run 서울에 배포되어 있으므로 **무시하고 `X`로 닫으시면 됩니다.**

### 4-2. 깔끔한 도메인 주소 설정
1. Vercel 프로젝트 선택 → 왼쪽 하단 **Settings** → **Domains**
2. **Add Existing** 클릭 → 원하는 주소(예: `philologue-ai.vercel.app`) 입력 후 **Production**에 연결
3. 자동 생성된 긴 임시 주소(`frontend-xxxx.vercel.app`) 우측 `⋯` → **Disconnect Domain**으로 정리
4. 최종 접속 확인: [https://philologue-ai.vercel.app](https://philologue-ai.vercel.app)

---

## 5단계. 로컬 PC 개발·테스트 실행 (Windows / Anaconda Prompt)

로컬에서 코드를 수정하고 테스트할 때는 터미널 2개를 엽니다.

### 터미널 1 — FastAPI 백엔드 (포트 `8080`)
```cmd
cd /d g:\jey\Dissertation_Article\philologue
pip install -r backend\requirements.txt
python -m uvicorn backend.main:app --reload --port 8080
```
- 상태 확인: `http://localhost:8080/api/health`

### 터미널 2 — Next.js 프런트엔드 (포트 `3000`)
`philologue\frontend\.env.local` 파일에 아래 한 줄이 있는지 확인합니다 *(Git에는 자동 제외됨)*:
```env
NEXT_PUBLIC_API_BASE=http://localhost:8080
```
실행:
```cmd
cd /d g:\jey\Dissertation_Article\philologue\frontend
npm install
npm run dev
```
- 접속 주소: `http://localhost:3000`

### GitHub 푸시 (자동 재배포)
로컬 수정 후 아래 명령어로 푸시하면 **Google Cloud Run + Vercel + Streamlit Cloud**가 모두 자동으로 최신 코드를 반영합니다.
```cmd
cd /d g:\jey\Dissertation_Article\philologue
git push origin main
git push ahubi main
```

---

## 6단계. 실전 트러블슈팅 FAQ (실제 해결 사례)

| 발생 증상 | 원인 | 해결 방법 |
| :--- | :--- | :--- |
| Windows 로컬 실행 시 `[WinError 10013] 액세스 권한에 의해 숨겨진 소켓...` | Windows Hyper-V/WSL이 `8000`, `8501`, `8800` 포트를 예약 점유 | 백엔드 포트를 **`--port 8080`**으로 변경하고 `frontend/.env.local`도 `http://localhost:8080`으로 맞춤 |
| Anaconda Prompt에서 `No module named uvicorn` | `(base)` 환경에 백엔드 패키지 미설치 | `pip install -r backend\requirements.txt` 1회 실행 |
| Cloud Run 빌드 중 `COPY failed: stat backend/requirements.txt: file not found` | Dockerfile 위치를 `/backend/Dockerfile`로 지정해 빌드 컨텍스트가 하위 폴더로 축소됨 | Cloud Run 서비스 소스 위치를 **루트 `/Dockerfile`**로 지정 |
| Cloud Build 트리거 수정 시 `저장` 버튼이 반응하지 않음 | `Dockerfile` ↔ `인라인` 전환 시 내부 치환 변수가 중복 생성됨 | 트리거를 수정하지 말고 Cloud Run에서 새 서비스를 `/Dockerfile`로 깨끗하게 재생성 (30초 소요) |
| Vercel에 FastAPI 프로젝트가 추가로 감지됨 | 저장소에 `frontend/`(Next.js)와 `backend/`(FastAPI)가 함께 존재 | `frontend`만 배포하고 FastAPI 감지 알림은 `X`로 닫기 |
| Google Cloud 비용이 걱정됨 | `Artifact Registry` 구버전 이미지 누적 가능성 | `결제 → 예산 및 알림` 설정 + 가끔 `Artifact Registry` 오래된 이미지 삭제 |
