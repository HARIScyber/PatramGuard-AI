# Note: Docker is not installed on the local development host.
# This Dockerfile is provided for deployment on Linux / GPU-connected environments (untested locally).
FROM python:3.11-slim AS dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libjpeg-dev zlib1g-dev libfreetype6-dev
COPY requirements.txt requirements-release.txt ./
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements-release.txt

FROM python:3.11-slim
COPY --from=dependencies /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app
ENV APP_ENV=production CORS_ORIGINS=""

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libgomp1 libjpeg62-turbo zlib1g libfreetype6 \
    && rm -rf /var/lib/apt/lists/*

COPY backend ./backend
COPY evaluation ./evaluation
COPY security_rules ./security_rules
COPY scripts ./scripts

RUN mkdir -p storage/uploads storage/pages storage/crops storage/quarantine storage/preprocessed

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
