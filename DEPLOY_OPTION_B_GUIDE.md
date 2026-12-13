# 필로로그 AI 옵션 B (Next.js + FastAPI + Supabase 서울 + Keep-Alive) 배포 가이드

기존 Streamlit 앱(`app.py`)은 그대로 유지하면서, **초고속 상용 표준 웹 아키텍처(Next.js 프런트엔드 + FastAPI 백엔드 + 기존 Supabase PostgreSQL + GitHub Actions Keep-Alive)**를 로컬 및 클라우드에서 실행하는 안내서입니다.

---

## 1. 로컬 PC에서 바로 실행해 보기 (2개 터미널)

### 터미널 1 — FastAPI 백엔드 (포트 8000)
```cmd
cd /d g:\jey\Dissertation_Article\philologue
python -m uvicorn backend.main:app --reload --port 8000
```
- 상태 확인: 브라우저에서 `http://localhost:8000/api/health` 열기

### 터미널 2 — Next.js 프런트엔드 (포트 3000)
```cmd
cd /d g:\jey\Dissertation_Article\philologue\frontend
npm install
npm run dev
```
- 접속 주소: `http://localhost:3000`
- 로그인 화면은 브라우저를 아무리 넓혀도 **420px 고정 폭 중앙 카드**로 깔끔하게 유지됩니다!

---

## 2. Supabase 7일 자동 일시중지 방지 (Keep-Alive, 비용 0원) 설정

저장소에 이미 `.github/workflows/supabase_keepalive.yml`과 `scripts/keepalive.py`가 포함되어 있습니다.

1. GitHub 저장소(`whiteVR/philologue-ai`) → **Settings** → **Secrets and variables** → **Actions** → **New repository secret** 클릭
2. 아래 2개 Secret을 등록합니다:
   - `DATABASE_URL`: 기존 Streamlit Cloud에 넣었던 Supabase Transaction Pooler URL (`postgresql://postgres.xxx:비밀번호@aws-1-ap-northeast-2.pooler.supabase.com:6543/postgres`)
   - `BACKEND_HEALTH_URL` *(선택)*: 백엔드 배포 후 `https://<백엔드-도메인>/api/health`
3. GitHub 상단 **Actions** 탭 → **Supabase Keep-Alive** → **Run workflow**를 한 번 눌러 정상 통과(초록 체크)를 확인하면, 이후 **3일마다 한국시간 오전 9시 자동 실행**되어 Supabase 7일 미사용 일시중지가 영구 방지됩니다.

---

## 3. 클라우드 초고속 배포 (서울 리전 + 슬립 없음)

### A. FastAPI 백엔드 배포 (Google Cloud Run 서울 `asia-northeast3` 또는 Railway)
- `philologue/backend/Dockerfile`이 이미 준비되어 있습니다.
- 환경변수 설정:
  - `DATABASE_URL` = Supabase Transaction Pooler URL
  - `GEMINI_API_KEY` = 구글 AI Studio 키
  - `GEMINI_MODEL` = `gemini-flash-lite-latest`
  - `PHILOLOGUE_TEACHER_CODE` = 교사 초대 코드
  - `CORS_ORIGIN_REGEX` = `https://.*\.vercel\.app`
- *(선택)* Cloud Run에서 **최소 인스턴스(Min instances) = 1**로 설정하면 백엔드도 슬립 없이 0.2초 만에 응답합니다.

### B. Next.js 프런트엔드 배포 (Vercel — 무료, 슬립 없음)
1. [vercel.com](https://vercel.com) 로그인 → **Add New Project** → `whiteVR/philologue-ai` 선택
2. **Root Directory**를 **`frontend`**로 지정
3. **Environment Variables**에 아래 1줄 추가:
   - `NEXT_PUBLIC_API_BASE` = `https://<배포된-FastAPI-백엔드-URL>`
4. **Deploy** 클릭 → 1분 내 전 세계/한국 엣지에서 **0.2초 만에 열리는 초고속 필로로그 AI** 완성!
