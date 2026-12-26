FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim-bookworm AS dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libjpeg-dev zlib1g-dev libfreetype6-dev
COPY requirements.txt requirements-release.txt ./
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements-release.txt

FROM python:3.11-slim-bookworm
COPY --from=dependencies /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1 APP_ENV=production CORS_ORIGINS="" PORT=8000 \
    DATABASE_URL=sqlite:////data/patramguard.db STORAGE_ROOT=/data/storage \
    BENCHMARK_RESULTS_DIR=/data/results OCR_ENGINE=tesseract \
    MAX_CONCURRENT_DOCUMENT_JOBS=1 OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr libgl1 libglib2.0-0 libgomp1 libjpeg62-turbo zlib1g libfreetype6 && rm -rf /var/lib/apt/lists/*
COPY backend/ ./backend/
COPY evaluation/ ./evaluation/
COPY security_rules/ ./security_rules/
COPY datasets/stress_tests/stress_bench_manifest.json ./datasets/stress_tests/
COPY --from=web /web/dist ./frontend/dist
RUN useradd --create-home --uid 10001 patramguard && mkdir /data && chown patramguard:patramguard /data
USER patramguard
CMD ["sh", "-c", "exec uvicorn backend.hosted:create_hosted_app --factory --host 0.0.0.0 --port \"$PORT\""]
