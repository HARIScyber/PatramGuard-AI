# Note: Docker is not installed on the local development host.
# This Dockerfile is provided for deployment on Linux / GPU-connected environments (untested locally).
FROM python:3.11-slim

WORKDIR /app
ENV APP_ENV=production CORS_ORIGINS=""

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY evaluation ./evaluation
COPY security_rules ./security_rules
COPY scripts ./scripts

RUN mkdir -p storage/uploads storage/pages storage/crops storage/quarantine storage/preprocessed

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
