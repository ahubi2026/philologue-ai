# 필로로그 AI FastAPI 백엔드 배포용 루트 Dockerfile (Google Cloud Run / Railway / Render 호환)
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY config.py db.py catalog.py prompts.py llm_client.py pii_guard.py diagnostic_data.py ./
COPY data/books.json ./data/books.json
COPY backend/ ./backend/

EXPOSE 8080

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
