# Google Cloud Run / Railway (서울 리전 asia-northeast3 권장) 배포용 Dockerfile
# 빌드 컨텍스트: philologue/ 루트 디렉터리
# 예: docker build -f backend/Dockerfile -t philologue-api .
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# 핵심 파이썬 엔진(db.py, prompts.py, llm_client.py, pii_guard.py, catalog.py, books.json)과 FastAPI 복사
COPY config.py db.py catalog.py prompts.py llm_client.py pii_guard.py diagnostic_data.py ./
COPY data/books.json ./data/books.json
COPY backend/ ./backend/

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
