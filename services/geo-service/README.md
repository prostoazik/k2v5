# Geo Service

Минимальный Go-сервис для управления местоположением водителей в реальном времени. Использует MongoDB для хранения и WebSocket для доставки обновлений в реальном времени.

## Структура проекта

- `main.go` - точка входа приложения
- `config.go` - управление конфигурацией и переменными окружения
- `db.go` - инициализация и управление подключением к MongoDB
- `models.go` - структуры данных
- `handlers.go` - обработчики HTTP запросов и WebSocket
- `go.mod` - модули зависимостей Go

## Зависимости

- **gin-gonic/gin** - веб-фреймворк
- **go.mongodb.org/mongo-driver** - драйвер MongoDB
- **gorilla/websocket** - поддержка WebSocket

## Установка и запуск

```bash
# Загрузить зависимости
go mod download

# Запустить сервис
go run .

# Или скомпилировать и запустить
go build -o geo-service
./geo-service
```

## API Endpoints

### GET /health
Проверка здоровья сервиса

**Ответ:**
```json
{
  "status": "healthy",
  "service": "geo-service"
}
```

### PUT /drivers/location
Обновить местоположение водителя

**Тело запроса:**
```json
{
  "driver_id": 1,
  "latitude": 55.7539,
  "longitude": 37.6208
}
```

**Ответ:**
```json
{
  "message": "Location updated successfully",
  "driver_id": 1,
  "latitude": 55.7539,
  "longitude": 37.6208
}
```

### WebSocket /ws/drivers
Подключиться к WebSocket для получения информации о ближайшем водителе в реальном времени

**Сообщение от сервера (каждые 2 сек):**
```json
{
  "type": "nearest_driver",
  "driver_id": 1,
  "latitude": 55.7539,
  "longitude": 37.6208,
  "updated_at": "2025-12-11T10:30:45Z"
}
```

Или если водителей нет:
```json
{
  "type": "no_drivers",
  "message": "No drivers available"
}
```

## Особенности

- ✅ Подключение к MongoDB
- ✅ PUT эндпоинт для сохранения местоположения водителя
- ✅ WebSocket эндпоинт для получения обновлений в реальном времени
- ✅ Быстрое сохранение данных (upsert операции)
- ✅ Загрузка конфигурации из переменных окружения

## Переменные окружения

- `MONGO_URI` - подключение к MongoDB (по умолчанию: `mongodb://admin:admin@localhost:27017`)
- `MONGO_DB_NAME` - имя БД (по умолчанию: `geo_db`)
- `PORT` - порт сервиса (по умолчанию: `8000`)
