# 📖 필로로그 AI — 상용 웹 아키텍처 가이드 (`Next.js + FastAPI · v2.1`)

> **읽고, 철학적으로 묻고, 스스로 판단하다**  
> 초고속 상용 웹 스택(**Vercel Next.js + Google Cloud Run 서울 FastAPI + Supabase 서울 PostgreSQL + Keep-Alive**)으로 업그레이드된 필로로그 AI 공식 문서입니다.

[![Web App](https://img.shields.io/badge/Vercel-philologue--ai.vercel.app-000000?logo=vercel&logoColor=white)](https://philologue-ai.vercel.app)
[![Backend API](https://img.shields.io/badge/Cloud_Run_Seoul-FastAPI_Live-4285F4?logo=googlecloud&logoColor=white)](https://philologue-ai-1096492542964.asia-northeast3.run.app/api/health)
[![Database](https://img.shields.io/badge/Supabase_Seoul-PostgreSQL_11_Tables_(RLS)-3ECF8E?logo=supabase&logoColor=white)](#2-시스템-아키텍처)
[![Keep-Alive](https://img.shields.io/badge/GitHub_Actions-3Day_Keep--Alive-2088FF?logo=githubactions&logoColor=white)](#5-장기-미사용-대응-및-운영-비용-0원-구조)

> [!NOTE]
> **문서 구분 안내**
> - **현재 문서 (`README_WEB_V2.md`)**: 최신 상용 웹 버전(**Next.js + FastAPI + Cloud Run 서울 + Vercel**) 안내서
> - **신규 웹 배포 가이드**: [DEPLOY_GUIDE_WEB_V2.md](./DEPLOY_GUIDE_WEB_V2.md)
> - **기존 Streamlit 버전 문서 (보존)**: [README.md](./README.md) · [DEPLOY_GUIDE.md](./DEPLOY_GUIDE.md)

---

## 1. 라이브 서비스 접속 주소

| 구분 | 서비스 URL | 역할 및 특징 |
| :--- | :--- | :--- |
| **메인 웹앱 (권장)** | [https://philologue-ai.vercel.app](https://philologue-ai.vercel.app) | **Next.js 15 + Tailwind CSS** (Vercel 글로벌/한국 엣지, 슬립 0초, 420px 고정폭 로그인 카드) |
| **백엔드 API 상태 확인** | [https://philologue-ai-1096492542964.asia-northeast3.run.app/api/health](https://philologue-ai-1096492542964.asia-northeast3.run.app/api/health) | **FastAPI** (Google Cloud Run 서울 `asia-northeast3`, Supabase 서울과 초저지연 통신) |
| **보조/백업 앱 (기존)** | [https://philologue-ai-2026.streamlit.app](https://philologue-ai-2026.streamlit.app) | 기존 Streamlit 앱 (동일한 Supabase DB 실시간 공유) |

---

## 2. 왜 업그레이드했는가? (기존 Streamlit vs 신규 웹 아키텍처)

기존 Streamlit 프로토타입에서 실제 교실 수업·연구 적용 시 발생하던 **화면 지연, 슬립 대기, 가로폭 늘어짐, DB 장기 미사용 일시중지** 문제를 해결하면서, 기존에 검증된 Python 핵심 교육 로직(`db.py`, `prompts.py`, `catalog.py`, `llm_client.py`, `pii_guard.py`, `diagnostic_data.py`)은 **100% 그대로 재사용**했습니다.

| 비교 항목 | 기존 Streamlit 버전 (`app.py`) | 신규 웹 아키텍처 (`Next.js + FastAPI`) |
| :--- | :--- | :--- |
| **화면 로딩 및 반응 속도** | 클릭마다 전체 Python 스크립트 재실행 | 브라우저 SPA 즉시 반응 + **실시간 SSE 스트리밍** |
| **한국 서버 지연 시간** | Streamlit Cloud(미국) ↔ Supabase(서울) 왕복 | **Vercel(한국 엣지) ↔ Cloud Run(서울) ↔ Supabase(서울)** 초저지연 |
| **초기 로그인 화면 UI** | 와이드 모니터에서 입력칸 가로폭 과도 확장 *(460px 보정 적용)* | 어떤 모니터 크기에서도 **420px 고정 폭 중앙 카드** 유지 |
| **DB 연결 효율** | 매 쿼리마다 신규 연결 생성 | **`psycopg_pool.ConnectionPool`** 커넥션 풀링 + 30초 도서 카탈로그 캐시 |
| **장기 미사용 대응** | 미사용 시 앱 슬립 + Supabase 7일 일시중지 위험 | Vercel 슬립 0초 + **GitHub Actions 3일 주기 Supabase Keep-Alive** |
| **데이터 호환성** | Supabase PostgreSQL 11개 테이블 (RLS) | **완전 동일 DB 공유** (기존 학생·교사 기록 100% 유지) |

---

## 3. 시스템 아키텍처

```mermaid
flowchart LR
    U["학생 · 교사 브라우저"] -->|HTTPS · 0초 슬립| FE["Vercel<br/>Next.js 15 프런트엔드<br/>philologue-ai.vercel.app"]
    FE -->|REST & SSE 스트리밍| BE["Google Cloud Run (서울)<br/>FastAPI 백엔드<br/>asia-northeast3"]
    BE -->|psycopg_pool · ~3ms| DB[("Supabase PostgreSQL (서울)<br/>ap-northeast-2 · 11 Tables RLS")]
    BE -->|실시간 SSE| LLM["Gemini / OpenAI API<br/>(모델 자동 폴백 + 데모 모드)"]
    GH["GitHub Actions<br/>3일 주기 Keep-Alive"] -->|SELECT 1 & /api/health| DB
    GH --> BE
```

### 저장소 디렉터리 구조 (신규 웹 스택 중심)

```text
philologue/
├── Dockerfile                        # Google Cloud Run 서울 배포용 루트 Docker 이미지
├── .dockerignore                     # 컨테이너 빌드 제외 목록 (frontend, 로컬 DB, .env 등)
├── backend/
│   ├── main.py                       # FastAPI REST + SSE 스트리밍 + 7종 CSV 내보내기 API
│   ├── requirements.txt              # FastAPI, Uvicorn, psycopg-pool 등 경량 의존성
│   └── Dockerfile                    # 보조 백엔드 Dockerfile
├── frontend/                         # Next.js 15.5.9 + TypeScript + Tailwind CSS (Vercel 루트)
│   └── src/
│       ├── app/page.tsx              # 통합 라우팅 · 세션 복원 · 상단 헤더
│       ├── lib/api.ts                # API 클라이언트 & SSE 스트림 리더
│       └── components/
│           ├── LoginView.tsx         # 420px 고정폭 로그인/회원가입 · 공용 PC 모드
│           ├── PledgeView.tsx        # 0단계 AI 사용 약속 서약
│           ├── DiagnosticView.tsx    # 사전/사후 QAR 4문항 진단 미니테스트
│           ├── LibraryView.tsx       # 60권 도서 + 교사 CMS + 학생 자기 질문(QAR 질문지 1·2)
│           ├── WritingView.tsx       # 원문 근거 인용 + 1차 해석 (첫 AI 대화 후 원본 잠금)
│           ├── ChatView.tsx          # 실시간 스트리밍 소크라테스 문답 + 메타 독자 비평 카드
│           ├── ReflectionView.tsx    # AI 없는 최종 판단 · 성찰일지 · 토론 질문
│           ├── CommunityView.tsx     # 익명 학급 탐구공동체 토론 보드 (Top 3 투표 · 댓글)
│           └── TeacherDashboard.tsx  # 교사 대시보드 (연구 통제 모드 · 사고 과정 · CMS · CSV 7종)
├── scripts/
│   └── keepalive.py                  # Supabase DB 핑 & 백엔드 헬스체크 스크립트
├── .github/workflows/
│   └── supabase_keepalive.yml        # 3일마다(한국시간 09:00) 자동 실행 워크플로
├── config.py · db.py · catalog.py    # 공용 핵심 Python 모듈 (커넥션 풀 · TTL 캐시)
├── prompts.py · llm_client.py        # 소크라테스 6규칙 · 가드레일 · SSE 스트리밍 클라이언트
├── pii_guard.py · diagnostic_data.py # PII 사전 차단/마스킹 · QAR 창작 지문 3종
└── app.py · views/                   # 기존 Streamlit 앱 (동일 핵심 모듈·DB 공유 유지)
```

---

## 4. 탑재된 교육·연구 핵심 기능 (`v2.0` 완전 이식)

신규 Next.js + FastAPI 버전에는 선행연구 기반 **v2.0 5대 핵심 메커니즘**이 모두 탑재되어 있습니다.

1. **📖 원문 근거 인용 & 1차 해석 원본 잠금 + 시범 도서 가드레일** *(김종윤 2025 · Bastani 외 2025)*  
   - 원문 근거 장면·쪽수·문장을 입력해야 1차 해석이 저장되며, 첫 AI 문답 진입 시 1차 원본(`is_baseline=1`)이 기준선으로 자동 잠깁니다.
   - 초5(`긴긴밤`), 중1(`일리아드·오디세이`), 고1(`정의란 무엇인가`) 시범 도서 3권에 교사 검증 핵심 장면·흔한 오개념 가드레일이 프롬프트로 주입됩니다.
2. **❓ 학생 자기 질문 생성 (QAR 질문지 1·2)** *(손혜숙 2024 · Raphael & Au 2005)*  
   - 학생이 직접 사실 확인 질문(질문지 1)과 나만의 쟁점 질문(질문지 2)을 생성하고, 스스로 만든 질문지 2로 4단계 전체 학습을 수행합니다.
3. **🔍 메타 독자 검증 카드** *(허준행 2025 · 한혜경 2025 · Malmqvist 2025)*  
   - 매 AI 응답 아래 4가지 오류 유형(`책에 없는 환각 / 무조건 동조·아첨 / 근거 없는 비약 / 정답·요약 유도`)과 원문 대조 근거 1문장을 기록합니다.
4. **🗣️ 학급 탐구공동체 토론 보드** *(정인선 2010 · Lipman 2003 · Garrison 외 2000)*  
   - 익명 동료 토론 질문 열람, **🏆 오늘의 교실 토론 안건 Top 3** 추천 투표, 공감·반론·꼬리질문 한 줄 댓글(PII 자동 차단).
5. **⚖️ 수준별 AI 턴 상한 & 연구·수업 통제 모드 + 익명 CSV 7종** *(Etkin 외 2025 · Kalyuga 2007 · Li 2025)*  
   - 수준별 최대 턴 자동 차별화(`기초 8턴 / 표준 6턴 / 심화 4턴`), 교사 대시보드 **연구·수업 통제 모드**(학생 수준·엔진 변경 잠금), `prompt_version` 자동 로깅, **PII 일괄 마스킹 익명 CSV 7종** 다운로드.

---

## 5. 장기 미사용 대응 및 운영 비용 (`0원` 구조)

| 구성 요소 | 적용 플랜 / 설정 | 월 예상 비용 | 장기 미사용 시 동작 |
| :--- | :--- | :---: | :--- |
| **Vercel (프런트엔드)** | Hobby (무료) | **0원** | 슬립 없음 — 몇 달 뒤 접속해도 즉시 로딩 |
| **Google Cloud Run (백엔드)** | 서울 `asia-northeast3`, `요청 기반`, 최소 `0` / 최대 `3` | **사실상 0원** *(월 200만 요청 무료)* | 미사용 시 자동 휴면(과금 0원), 첫 요청 시 1~3초 만에 자동 기동 |
| **Supabase (PostgreSQL)** | Free (서울 `ap-northeast-2`) | **0원** | **GitHub Actions Keep-Alive**가 3일마다 `SELECT 1` 수행 → **7일 일시중지 영구 방지** |
| **GitHub Actions** | Public 저장소 무료 | **0원** | 3일마다 한국시간 오전 9시 자동 실행 |
| **Gemini AI Studio** | 무료 등급 (`gemini-flash-lite-latest`) | **0원** | 일일 학생별 한도(`40회/일`) 및 예비 모델 자동 전환 적용 |

> [!TIP]
> Google Cloud Run에 코드를 수십 번 이상 반복 배포하면 `Artifact Registry`에 과거 Docker 이미지가 누적되어 500MB 무료 용량을 넘길 수 있습니다(초과 시 GB당 약 130원). 가끔 `Artifact Registry → cloud-run-source-deploy`에서 오래된 이미지를 정리하고, **Google Cloud 결제 → 예산 및 알림**을 설정해 두면 안심하고 0원으로 운영할 수 있습니다.

---

## 6. 로컬 PC 빠른 실행 (Windows 기준)

상세한 클라우드 배포 및 트러블슈팅 절차는 [DEPLOY_GUIDE_WEB_V2.md](./DEPLOY_GUIDE_WEB_V2.md)를 참고하세요.

### 터미널 1 — FastAPI 백엔드 (포트 `8080` 권장)
```cmd
cd /d g:\jey\Dissertation_Article\philologue
pip install -r backend\requirements.txt
python -m uvicorn backend.main:app --reload --port 8080
```
- 상태 확인: `http://localhost:8080/api/health`  
  *(참고: Windows Hyper-V 예약 포트 충돌 `[WinError 10013]`을 피하기 위해 8000 대신 `8080` 포트를 권장합니다.)*

### 터미널 2 — Next.js 프런트엔드 (포트 `3000`)
```cmd
cd /d g:\jey\Dissertation_Article\philologue\frontend
echo NEXT_PUBLIC_API_BASE=http://localhost:8080> .env.local
npm install
npm run dev
```
- 접속 주소: `http://localhost:3000`

---

## 7. 연구 윤리 및 보안 유의사항

- 모든 비밀번호는 PBKDF2 해시로, 세션 토큰은 SHA-256 해시로 저장되며, Supabase **11개 전 테이블에 RLS(Row Level Security)**가 활성화되어 있습니다.
- `.env`, `frontend/.env.local`, `data/philologue.db` 등 민감 정보 및 로컬 DB 파일은 `.gitignore`로 GitHub 업로드에서 자동 제외됩니다.
- 시연·리허설용 가상 데이터는 기능 검증 전용이며, 실제 학교 현장 연구 적용 시 기관 IRB 승인 및 서면 동의를 선행해야 합니다.
