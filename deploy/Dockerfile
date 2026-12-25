FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 APP_ENV=production CORS_ORIGINS="" PORT=8000 \
    DATABASE_URL=sqlite:////data/patramguard.db STORAGE_ROOT=/data/storage \
    BENCHMARK_RESULTS_DIR=/data/results OCR_ENGINE=tesseract \
    MAX_CONCURRENT_DOCUMENT_JOBS=1 OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
COPY evaluation/ ./evaluation/
COPY security_rules/ ./security_rules/
COPY datasets/stress_tests/stress_bench_manifest.json ./datasets/stress_tests/
COPY --from=web /web/dist ./frontend/dist
RUN useradd --create-home --uid 10001 patramguard && mkdir /data && chown patramguard:patramguard /data
USER patramguard
CMD ["sh", "-c", "exec uvicorn backend.hosted:create_hosted_app --factory --host 0.0.0.0 --port \"$PORT\""]
