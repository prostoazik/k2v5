# === STAGE 1: Build Stage ===
# ВАЖНО: "as builder" дает имя этой стадии, чтобы мы могли копировать из нее позже
FROM python:3.11-slim as builder

# Установка зависимостей для сборки psycopg2
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# === STAGE 2: Final Image Stage ===
FROM python:3.11-slim

# КРИТИЧНО: Отключаем буферизацию логов, чтобы видеть принты сразу
ENV PYTHONUNBUFFERED=1

# Установка runtime-библиотек для postgres
RUN apt-get update && apt-get install -y \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Теперь эта команда сработает, так как "builder" определен выше
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY . .

# Запуск
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5000"]