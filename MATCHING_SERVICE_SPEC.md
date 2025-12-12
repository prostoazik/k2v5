# Matching Service (Сервис Диспетчеризации) — Спецификация

## 📋 Оглавление
1. [Назначение](#назначение)
2. [Архитектура и взаимодействие](#архитектура-и-взаимодействие)
3. [API Endpoints](#api-endpoints)
4. [Модели данных](#модели-данных)
5. [Алгоритмы диспетчеризации](#алгоритмы-диспетчеризации)
6. [Интеграция с Geo-Service](#интеграция-с-geo-service)
7. [Kafka Event Flow](#kafka-event-flow)
8. [Dependency Graph](#dependency-graph)

---

## Назначение

**Matching Service** — это ядро системы диспетчеризации, отвечающее за:
- Поиск оптимального водителя для заказа (matching algorithm)
- Расчёт расстояний и времени прибытия через Geo-Service
- Управление статусом заказов и назначениями водителей
- Отправка уведомлений в Kafka для других сервисов
- Обработка отказов и переназначения

**Ключевая ответственность:** Связать данные Order, User (drivers) и Geo для принятия решения о соответствии.

---

## Архитектура и взаимодействие

```
┌─────────────────┐
│  Order Service  │ (создание заказов)
└────────┬────────┘
         │ ORDER_CREATED event
         │
    ┌────▼──────────────────────────────┐
    │                                    │
    │    🔴 MATCHING SERVICE 🔴         │ ← NEW CORE SERVICE
    │    (Диспетчеризация + Matching)   │
    │                                    │
    └────┬─────────────┬────────┬────────┘
         │             │        │
         │ Geo Query   │ Order  │ Driver Status
         │             │ Update │
    ┌────▼──────┐  ┌──▼──┐  ┌──▼───────┐
    │ Geo-Service│  │User │  │ Kafka    │
    │ (Go+Mongo) │  │Svc  │  │ Topics   │
    └───────────┘  └─────┘  └──────────┘
         
Event Flow: ORDER_CREATED → MATCHING_REQUESTED → DRIVER_ASSIGNED → ORDER_CONFIRMED
```

---

## API Endpoints

### Public API

#### 1. **POST /match**
Запросить диспетчеризацию для заказа.

**Request:**
```json
{
  "order_id": 123,
  "start_location": {
    "address": "123 Main St",
    "latitude": 40.7128,
    "longitude": -74.0060
  },
  "end_location": {
    "address": "456 Broadway",
    "latitude": 40.7580,
    "longitude": -73.9855
  },
  "radius_km": 5,
  "max_wait_seconds": 300
}
```

**Response (200 OK):**
```json
{
  "order_id": 123,
  "status": "matching_in_progress",
  "request_id": "match-req-uuid",
  "estimated_wait_seconds": 45,
  "timestamp": "2025-12-12T01:30:00Z"
}
```

#### 2. **GET /match/{order_id}/status**
Получить статус диспетчеризации.

**Response:**
```json
{
  "order_id": 123,
  "status": "driver_assigned",
  "driver_id": 456,
  "driver_name": "John Doe",
  "driver_location": {
    "latitude": 40.7050,
    "longitude": -73.9870
  },
  "eta_seconds": 300,
  "assigned_at": "2025-12-12T01:31:00Z"
}
```

#### 3. **POST /match/{order_id}/confirm**
Подтвердить назначенного водителя.

**Request:**
```json
{
  "driver_id": 456
}
```

**Response:**
```json
{
  "order_id": 123,
  "driver_id": 456,
  "status": "confirmed",
  "confirmation_token": "token-uuid"
}
```

#### 4. **POST /match/{order_id}/cancel**
Отменить диспетчеризацию (если нет водителя в течение timeout).

**Response:**
```json
{
  "order_id": 123,
  "status": "matching_timeout",
  "reason": "No driver available within radius"
}
```

### Internal API (для Event Processing)

#### 5. **POST /internal/on-order-created**
Обработать событие ORDER_CREATED из Order Service.

**Request (от Kafka consumer):**
```json
{
  "order_id": 123,
  "client_id": 789,
  "start_location": {...},
  "end_location": {...},
  "event_id": "evt-uuid"
}
```

#### 6. **POST /internal/on-driver-status-changed**
Обработать обновление статуса водителя.

**Request:**
```json
{
  "driver_id": 456,
  "status": "available",
  "location": {
    "latitude": 40.7100,
    "longitude": -73.9900
  }
}
```

---

## Модели данных

### MatchingRequest (Primary Entity)
```
{
  id: UUID,
  order_id: int,
  status: enum ["pending", "matching_in_progress", "driver_found", "confirmed", "timeout", "cancelled"],
  
  // Order Data
  start_location: GeoPoint,
  end_location: GeoPoint,
  radius_km: float,
  max_wait_seconds: int,
  
  // Match Result
  assigned_driver_id: int | null,
  assigned_at: timestamp | null,
  eta_seconds: int | null,
  
  // Metadata
  created_at: timestamp,
  updated_at: timestamp,
  timeout_at: timestamp
}
```

### DriverCandidate (Temporary)
```
{
  driver_id: int,
  current_location: GeoPoint,
  distance_km: float,
  eta_seconds: int,
  rating: float (0-5),
  is_available: bool,
  completed_orders: int,
  score: float  // computed: (5 - distance) * rating * (1 + completed_orders/100)
}
```

### Storage: MongoDB (geo_db)

**Collections:**
- `matching_requests` — истории всех диспетчеризаций
- `driver_locations` (TTL: 5 min) — текущие локации водителей
- `matching_metrics` — метрики для анализа

---

## Алгоритмы диспетчеризации

### Algorithm: Smart Matching (версия 1)

**Входные данные:**
- Order location (start, end)
- Available drivers with locations
- Driver ratings, completion history
- Current time

**Процесс:**

```
1. GEO FILTER
   Получить всех водителей в радиусе R км от start_location:
   - Запрос к Geo-Service: GET /drivers/nearby?lat=X&lon=Y&radius_km=5
   - Результат: [driver_id, distance, eta]

2. SCORE COMPUTATION
   Для каждого водителя рассчитать score:
   
   score = (
     (1 - normalized_distance) * 0.5 +     // ближе = выше балл
     (driver_rating / 5) * 0.3 +             // рейтинг водителя
     (completion_rate) * 0.2                 // успешные доставки
   ) * availability_boost
   
   Где availability_boost = 1.5 если водитель свободен > 10 мин, 1.0 иначе

3. RANKING
   Отсортировать водителей по score (DESC)

4. ASSIGNMENT
   a) Предложить топ-3 водителям через Kafka/WebSocket (параллельно)
   b) Таймаут: ждать первого подтверждения (max_wait_seconds)
   c) Если водитель отказал → переходим к следующему в списке
   d) Если все отказали → timeout, уведомить Order Service

5. CONFIRMATION
   Отправить DRIVER_ASSIGNED + ORDER_CONFIRMED события в Kafka
```

**Псевдокод:**

```python
def match_order(order: Order, radius_km: float, max_wait: int):
    # 1. GEO FILTER
    nearby_drivers = geo_service.get_drivers_nearby(
        order.start_location,
        radius_km
    )
    
    if not nearby_drivers:
        return MatchResult(status="no_drivers_available")
    
    # 2. SCORE
    candidates = [
        {
            driver_id: d.id,
            distance: d.distance,
            score: compute_score(d),
            eta: d.eta
        }
        for d in nearby_drivers
    ]
    
    # 3. RANK
    candidates = sorted(candidates, key=lambda x: x['score'], reverse=True)
    
    # 4. OFFER (with timeout)
    for candidate in candidates[:3]:
        driver_accepted = await offer_to_driver(
            driver_id=candidate.driver_id,
            order_id=order.id,
            timeout_seconds=max_wait
        )
        
        if driver_accepted:
            # 5. CONFIRM
            return MatchResult(
                status="confirmed",
                driver_id=candidate.driver_id,
                eta=candidate.eta
            )
    
    return MatchResult(status="timeout")
```

---

## Интеграция с Geo-Service

### Geo-Service Responsibilities (Go + MongoDB)

**Текущие функции:**
- Хранение geo-индексов поездок
- 2D индексирование по координатам (MongoDB geospatial)

**Новые функции для Matching Service:**

#### 1. **GET /drivers/nearby**
```
Query: /drivers/nearby?lat=40.7128&lon=-74.0060&radius_km=5&limit=10

Response:
[
  {
    driver_id: 456,
    distance_km: 2.3,
    eta_seconds: 180,
    current_location: { latitude, longitude }
  },
  ...
]
```

**Реализация:** 
- MongoDB geospatial query: `$near` operator
- Индекс: `db.driver_locations.createIndex({ location: "2dsphere" })`

#### 2. **GET /route/estimate**
```
Query: /route/estimate?start_lat=40.7128&start_lon=-74.0060&end_lat=40.7580&end_lon=-73.9855

Response:
{
  distance_km: 2.5,
  eta_seconds: 420,
  polyline: "encoded_polyline"
}
```

**Реализация:**
- Простой расчёт по Haversine формуле (быстро)
- Или интеграция с Google Maps API (если требуется точность)

#### 3. **POST /driver-locations/update**
```
Request:
{
  driver_id: 456,
  location: { latitude, longitude },
  timestamp: "2025-12-12T01:30:00Z"
}

Response: { status: "ok" }
```

**Реализация:**
- Обновление в MongoDB с TTL (5 минут автоудаления)
- Используется Kafka topic: `DRIVER_LOCATION_UPDATED`

### Call Sequence (Matching Service → Geo-Service)

```
Matching Service                 Geo-Service
    │                               │
    ├─ POST /orders/created ────────► 1. Receive ORDER_CREATED event
    │                               │
    ├─ GET /drivers/nearby ────────► 2. Query nearby drivers
    │                          ┌────┘
    │                          │ (returns top drivers by distance)
    │
    ├─ GET /route/estimate ────────► 3. Calc ETA for top candidates
    │                          ┌────┘
    │                          │ (returns distance + time)
    │
    └─ Score & assign driver        4. Broadcast DRIVER_ASSIGNED event
```

---

## Kafka Event Flow

### Topics

#### 1. **ORDER_CREATED** (from Order Service)
```json
{
  "event_id": "evt-uuid",
  "order_id": 123,
  "client_id": 789,
  "start_location": { "latitude": 40.7128, "longitude": -74.0060 },
  "end_location": { "latitude": 40.7580, "longitude": -73.9855 },
  "timestamp": "2025-12-12T01:30:00Z"
}
```

**Consumer:** Matching Service
**Action:** Initiate matching process

---

#### 2. **MATCHING_REQUESTED** (from Matching Service)
```json
{
  "event_id": "match-req-uuid",
  "order_id": 123,
  "radius_km": 5,
  "max_wait_seconds": 300,
  "candidates": [
    { "driver_id": 456, "score": 0.85 },
    { "driver_id": 789, "score": 0.72 }
  ],
  "timestamp": "2025-12-12T01:30:05Z"
}
```

**Consumer:** Driver Notification Service, Metrics Service
**Action:** Notify drivers of available orders

---

#### 3. **DRIVER_ACCEPTED** (from Driver Mobile App / via WebSocket)
```json
{
  "event_id": "driver-accept-uuid",
  "order_id": 123,
  "driver_id": 456,
  "timestamp": "2025-12-12T01:30:15Z"
}
```

**Consumer:** Matching Service
**Action:** Confirm match, move to next state

---

#### 4. **DRIVER_ASSIGNED** (from Matching Service)
```json
{
  "event_id": "driver-assign-uuid",
  "order_id": 123,
  "driver_id": 456,
  "driver_name": "John Doe",
  "eta_seconds": 300,
  "driver_phone": "+1-555-0123",
  "timestamp": "2025-12-12T01:30:20Z"
}
```

**Consumers:** Order Service, Client Notification Service, Analytics
**Action:** Update order status, send SMS/push to client

---

#### 5. **DRIVER_LOCATION_UPDATED** (from Driver Mobile App)
```json
{
  "event_id": "location-uuid",
  "driver_id": 456,
  "location": { "latitude": 40.7100, "longitude": -73.9900 },
  "timestamp": "2025-12-12T01:30:22Z"
}
```

**Consumer:** Geo-Service, Matching Service (for real-time ETA updates)
**Action:** Update driver location, recalculate ETA

---

### Event State Machine

```
┌──────────────────────────────────────────────────────────────────┐
│                         ORDER LIFECYCLE                           │
└──────────────────────────────────────────────────────────────────┘

Order Service              Matching Service              Driver Service
     │                            │                             │
     ├─ ORDER_CREATED ───────────►│                             │
     │                            │                             │
     │                            ├─ Geo Query                  │
     │                            │ (get nearby drivers)         │
     │                            │                             │
     │                            ├─ Score Candidates           │
     │                            │                             │
     │                            ├─ MATCHING_REQUESTED ───────►│
     │                            │ (broadcast to drivers)       │
     │                            │                    ◄────────┤
     │                            │                 DRIVER_ACCEPTED
     │                            │                             │
     │ ◄──── DRIVER_ASSIGNED ─────┤                             │
     │                            │                             │
     ├─ Update Order Status       │                             │
     │                            │                             │
     └─ TRIP_STARTED EVENT        │                             │
                                  │                      DRIVER_ARRIVED
                                  │ ◄─────────────────────────│
                                  │                             │
                              [ETA Updates]                      │
                                  │ ───────────────────────────►│
                                  │       (real-time tracking)   │
                                  │                             │
```

---

## Dependency Graph

```
┌─────────────────────────────────────────────────────────────────┐
│                    MATCHING SERVICE DEPENDENCIES                  │
└─────────────────────────────────────────────────────────────────┘

┌──────────────────────┐
│  Matching Service    │
│  (NEW - Core Logic)  │
└──────────────────────┘
         │
         ├─► Geo-Service (Go + MongoDB)
         │   - GET /drivers/nearby
         │   - GET /route/estimate
         │   - POST /driver-locations/update
         │
         ├─► User Service (Python/FastAPI)
         │   - GET /drivers/{id}
         │   - GET /drivers/{id}/rating
         │
         ├─► Order Service (Python/FastAPI)
         │   - GET /orders/{id}
         │   - PUT /orders/{id}/status
         │
         ├─► Kafka (Event Bus)
         │   - Topics: ORDER_CREATED, DRIVER_ASSIGNED, DRIVER_LOCATION_UPDATED
         │   - Producer: MATCHING_REQUESTED, DRIVER_ASSIGNED, MATCHING_TIMEOUT
         │
         └─► PostgreSQL (Order + User DB)
             - Read: driver ratings, order history
             - Write: matching metrics
```

---

## 🔄 Request Flow Example

**Сценарий:** Клиент создал заказ, нужна диспетчеризация

```
1. Client calls: POST /orders (via API Gateway)
   └─► Order Service creates order_id=123, status="pending"
   
2. Order Service publishes: Kafka ORDER_CREATED
   └─► Topic: orders-created
   └─► Payload: { order_id: 123, start: {...}, end: {...} }
   
3. Matching Service consumes ORDER_CREATED
   └─► Validates order
   └─► Extracts location, radius, timeout
   
4. Matching Service calls: Geo-Service GET /drivers/nearby
   └─► Geo-Service returns: [driver_456 (2.3km), driver_789 (3.1km), ...]
   
5. Matching Service calls: Geo-Service GET /route/estimate (for each)
   └─► Receives ETA for each candidate
   
6. Matching Service computes scores for each driver
   └─► Score = distance + rating + completion_rate
   
7. Matching Service publishes: Kafka MATCHING_REQUESTED
   └─► Topic: matching-requested
   └─► Consumers: Driver Notification Service, Analytics
   
8. Driver App (WebSocket) receives notification
   └─► User taps "Accept"
   
9. Driver App publishes: Kafka DRIVER_ACCEPTED
   └─► Topic: driver-responses
   
10. Matching Service consumes DRIVER_ACCEPTED
    └─► Confirms match
    └─► Publishes DRIVER_ASSIGNED
    
11. Order Service consumes DRIVER_ASSIGNED
    └─► Updates order status to "driver_assigned"
    └─► Calls Client Notification Service
    
12. Client receives SMS/push: "Driver John (5★) is coming in 5 minutes"
```

---

## Implementation Stack (Tentative)

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **Language** | Python (FastAPI) or Go | High concurrency, easy to scale |
| **Database** | MongoDB (same as Geo-Service) | Geospatial queries, JSON structure |
| **Caching** | Redis | Real-time driver locations (cache) |
| **Event Bus** | Kafka | Async communication, decoupling |
| **Metrics** | Prometheus + Grafana | Monitor matching success rate, ETA accuracy |
| **Logging** | ELK Stack | Trace order lifecycle |

---

## Next Steps

1. **Phase 1:** Implement Matching Service core (Python/FastAPI)
   - Endpoints 1-4 (public API)
   - Basic matching algorithm
   - Kafka consumer for ORDER_CREATED

2. **Phase 2:** Integrate with Geo-Service
   - Implement Geo-Service endpoints (GET /drivers/nearby, GET /route/estimate)
   - Implement driver location updates

3. **Phase 3:** Add Kafka event flow
   - Producers: MATCHING_REQUESTED, DRIVER_ASSIGNED
   - Consumers: ORDER_CREATED, DRIVER_ACCEPTED, DRIVER_LOCATION_UPDATED

4. **Phase 4:** Optimize & monitor
   - Add Redis caching for driver locations
   - Implement metrics collection
   - Add health checks and resilience patterns

---

**Document Version:** 1.0  
**Date:** 2025-12-12  
**Author:** Architecture Team
