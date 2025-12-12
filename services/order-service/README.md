# Order Service

Микросервис для управления заказами. Использует FastAPI, SQLAlchemy и асинхронный доступ к Kafka.

## Структура проекта

- `main.py` - главное FastAPI приложение
- `models.py` - SQLAlchemy модели БД
- `schemas.py` - Pydantic схемы для валидации данных
- `database.py` - конфигурация подключения к PostgreSQL
- `config.py` - конфигурация приложения
- `kafka_producer.py` - асинхронный Kafka producer
- `requirements.txt` - зависимости Python

## Установка и запуск

```bash
pip install -r requirements.txt
python main.py
```

## API Endpoints

### POST /orders
Создать новый заказ

**Параметры запроса:**
```json
{
  "client_id": 1,
  "start_location": {
    "address": "Москва, Красная площадь",
    "latitude": 55.7539,
    "longitude": 37.6208
  },
  "end_location": {
    "address": "Москва, ул. Пушкина",
    "latitude": 55.7614,
    "longitude": 37.6245
  }
}
```

### GET /orders/{order_id}
Получить информацию о заказе

### GET /health
Проверка здоровья сервиса

## Особенности

- ✅ Подключение к PostgreSQL с переменными окружения из docker-compose
- ✅ SQLAlchemy ORM для работы с БД
- ✅ Модель Order с полями: id, client_id, status, start_location, end_location
- ✅ POST эндпоинт для создания заказов
- ✅ Асинхронная отправка событий в Kafka после создания заказа
- ✅ Enum для статусов заказа (PENDING, ACCEPTED, COMPLETED)
