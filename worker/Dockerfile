FROM python:3.11-slim

WORKDIR /app

# Instalar dependências de sistema necessárias para Docling, OCR e processamento de mídia
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    libgl1 \
    libglib2.0-0 \
    tesseract-ocr \
    tesseract-ocr-por \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY worker/requirements.txt /app/worker/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /app/worker/requirements.txt

# Copiar worker e backend (para módulos de config e database compartilhados)
COPY worker/ /app/worker/
COPY backend/ /app/backend/

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV ENVIRONMENT=production

CMD ["python", "-m", "worker.app.worker"]
