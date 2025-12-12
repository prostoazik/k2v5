# Используем официальный образ Python 3.11-slim как базовый
FROM python:3.11-slim

# Установить рабочую директорию
WORKDIR /app

# Установить переменные окружения
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Скопировать файл зависимостей
COPY requirements.txt .

# Установить зависимости
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# Скопировать весь код приложения
COPY . .

# Открыть порт 8000
EXPOSE 8000

# Команда для запуска приложения
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
