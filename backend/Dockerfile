FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Optional real local AI engines (OCR via RapidOCR, offline Whisper, NLLB).
# Enable with: docker compose build --build-arg INSTALL_LOCAL_AI=true backend
ARG INSTALL_LOCAL_AI=false
COPY backend/requirements-local-ai.txt /app/requirements-local-ai.txt
RUN if [ "$INSTALL_LOCAL_AI" = "true" ]; then pip install --no-cache-dir -r /app/requirements-local-ai.txt; fi

ENV HF_HOME=/app/storage/hf-cache
RUN mkdir -p /app/storage/hf-cache

COPY backend/app /app/app
COPY migrations /app/migrations

RUN mkdir -p /app/storage/files

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
