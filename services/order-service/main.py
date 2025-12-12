import sys
import logging

logging.info("main.py loaded")

from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from config import settings
from database import get_db, init_db
from models import Order
from schemas import OrderCreate, OrderResponse
from kafka_producer import init_kafka, close_kafka, send_order_created_event, kafka_available
from contextlib import asynccontextmanager

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
)

print("app created", file=sys.stderr)

async def startup():
    print("Starting startup", file=sys.stderr)
    init_db()
    print("init_db done", file=sys.stderr)
    await init_kafka()
    print("init_kafka done", file=sys.stderr)

async def shutdown():
    await close_kafka()

app.add_event_handler("startup", startup)
app.add_event_handler("shutdown", shutdown)


@app.on_event("shutdown")
async def shutdown():
    """Очистка при остановке приложения"""
    await close_kafka()


@app.get("/health")
async def health_check():
    """Проверка здоровья сервиса (базовая)"""
    return {"status": "healthy", "service": "order-service"}


@app.get("/ready")
async def readiness_check():
    """Проверка готовности сервиса (включая зависимости)"""
    try:
        db = next(get_db())
        db.close()
    except Exception as e:
        return {"status": "not_ready", "reason": f"Database not available: {e}"}, 503
    
    return {
        "status": "ready",
        "service": "order-service",
        "kafka_available": True,
        "database": "available"
    }


async def send_order_event(order_id: int, start_coords: dict, end_coords: dict):
    """Фоновая задача для отправки события в Kafka"""
    await send_order_created_event(order_id, start_coords, end_coords)


@app.post("/orders", response_model=OrderResponse)
async def create_order(
    order_data: OrderCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Создать новый заказ
    
    - **client_id**: ID клиента
    - **start_location**: Координаты начальной точки (address, latitude, longitude)
    - **end_location**: Координаты конечной точки (address, latitude, longitude)
    """
    
    # Создать новый заказ
    order = Order(
        client_id=order_data.client_id,
        start_location=order_data.start_location.address,
        start_latitude=order_data.start_location.latitude,
        start_longitude=order_data.start_location.longitude,
        end_location=order_data.end_location.address,
        end_latitude=order_data.end_location.latitude,
        end_longitude=order_data.end_location.longitude,
    )
    
    db.add(order)
    db.commit()
    db.refresh(order)
    
    # Асинхронно отправить событие в Kafka
    start_coords = {
        "address": order.start_location,
        "latitude": order.start_latitude,
        "longitude": order.start_longitude
    }
    end_coords = {
        "address": order.end_location,
        "latitude": order.end_latitude,
        "longitude": order.end_longitude
    }
    
    background_tasks.add_task(send_order_event, order.id, start_coords, end_coords)
    
    return order


@app.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(order_id: int, db: Session = Depends(get_db)):
    """Получить информацию о заказе по ID"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
