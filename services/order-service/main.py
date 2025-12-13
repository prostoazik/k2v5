import sys
import logging
import math

logging.info("main.py loaded")

from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi import Body
from sqlalchemy.orm import Session
from sqlalchemy import text
from pathlib import Path
from config import settings
from database import get_db, init_db, engine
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
    # Apply SQL migrations (if any) before initializing DB models
    migrations_dir = Path(__file__).resolve().parent / ".." / "migrations"
    migrations_dir = migrations_dir.resolve()
    if migrations_dir.exists():
        sql_files = sorted(migrations_dir.glob("*.sql"))
        for f in sql_files:
            try:
                sql_text = f.read_text()
                with engine.begin() as conn:
                    conn.execute(text(sql_text))
                print(f"Applied migration: {f.name}", file=sys.stderr)
            except Exception as e:
                print(f"Warning: failed to apply migration {f.name}: {e}", file=sys.stderr)

    init_db()
    print("init_db done", file=sys.stderr)

    # Ensure PostGIS extension exists (best-effort)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis;"))
            print("PostGIS extension ensured", file=sys.stderr)
    except Exception as e:
        print(f"Warning: failed to ensure PostGIS extension: {e}", file=sys.stderr)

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


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def calculate_price(db: Session, start_lat: float, start_lon: float, end_lat: float | None, end_lon: float | None) -> float | None:
    # Если нет конечной точки — это поездка по таксометру, цена считается позже
    if end_lat is None or end_lon is None:
        return None

    # Попытаться найти тариф по зоне start
    try:
        sql = '''
        SELECT t.base_price::float AS base_price, t.price_per_km::float AS price_per_km
        FROM zones z JOIN tariffs t ON t.zone_id = z.id
        WHERE ST_Contains(z.polygon, ST_SetSRID(ST_Point(:lon, :lat), 4326))
        LIMIT 1
        '''
        res = db.execute(sql, {"lon": start_lon, "lat": start_lat}).fetchone()
        if res:
            base_price = res[0] or 0.0
            per_km = res[1] or 0.0
        else:
            base_price = 50.0
            per_km = 10.0
    except Exception:
        base_price = 50.0
        per_km = 10.0

    dist = haversine_km(start_lat, start_lon, end_lat, end_lon)
    price = base_price + dist * per_km
    return round(price, 2)


# --- Zones / Tariffs CRUD ---
@app.post('/zones')
async def create_zone(payload: dict = Body(...), db: Session = Depends(get_db)):
    """Ожидает JSON: {name: str, polygon: GeoJSON obj, base_price: float, price_per_km: float, price_per_min: float}
    """
    name = payload.get('name')
    polygon = payload.get('polygon')
    base_price = float(payload.get('base_price', 0.0))
    price_per_km = float(payload.get('price_per_km', 0.0))
    price_per_min = float(payload.get('price_per_min', 0.0))
    if not name or not polygon:
        raise HTTPException(status_code=400, detail='name and polygon required')

    import json as _json
    geojson_text = _json.dumps(polygon)

    try:
        res = db.execute(text("""
            INSERT INTO zones (name, polygon) VALUES (:name, ST_SetSRID(ST_GeomFromGeoJSON(:geojson),4326)) RETURNING id
        """), {"name": name, "geojson": geojson_text})
        zone_id = res.fetchone()[0]
        db.execute(text("INSERT INTO tariffs (zone_id, base_price, price_per_km, price_per_min) VALUES (:z,:b,:k,:m)"), {"z": zone_id, "b": base_price, "k": price_per_km, "m": price_per_min})
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    return {"id": zone_id}


@app.get('/zones')
async def list_zones(db: Session = Depends(get_db)):
    try:
        res = db.execute(text("SELECT z.id, z.name, ST_AsGeoJSON(z.polygon) as geojson, t.base_price::float, t.price_per_km::float, t.price_per_min::float FROM zones z LEFT JOIN tariffs t ON t.zone_id = z.id"))
        rows = []
        for r in res.fetchall():
            rows.append({
                "id": r[0],
                "name": r[1],
                "polygon": _parse_geojson(r[2]),
                "base_price": r[3],
                "price_per_km": r[4],
                "price_per_min": r[5],
            })
        return rows
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _parse_geojson(s):
    try:
        import json
        return json.loads(s) if s else None
    except Exception:
        return None


@app.get('/zones/{zone_id}')
async def get_zone(zone_id: int, db: Session = Depends(get_db)):
    res = db.execute(text("SELECT z.id, z.name, ST_AsGeoJSON(z.polygon) as geojson, t.base_price::float, t.price_per_km::float, t.price_per_min::float FROM zones z LEFT JOIN tariffs t ON t.zone_id = z.id WHERE z.id = :id"), {"id": zone_id})
    row = res.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail='Zone not found')
    return {"id": row[0], "name": row[1], "polygon": _parse_geojson(row[2]), "base_price": row[3], "price_per_km": row[4], "price_per_min": row[5]}


@app.put('/zones/{zone_id}')
async def update_zone(zone_id: int, payload: dict = Body(...), db: Session = Depends(get_db)):
    name = payload.get('name')
    polygon = payload.get('polygon')
    base_price = payload.get('base_price')
    price_per_km = payload.get('price_per_km')
    price_per_min = payload.get('price_per_min')
    try:
        if name:
            db.execute(text("UPDATE zones SET name = :n WHERE id = :id"), {"n": name, "id": zone_id})
        if polygon:
            import json as _json
            db.execute(text("UPDATE zones SET polygon = ST_SetSRID(ST_GeomFromGeoJSON(:geojson),4326) WHERE id = :id"), {"geojson": _json.dumps(polygon), "id": zone_id})
        if any(v is not None for v in (base_price, price_per_km, price_per_min)):
            db.execute(text("UPDATE tariffs SET base_price = COALESCE(:b, base_price), price_per_km = COALESCE(:k, price_per_km), price_per_min = COALESCE(:m, price_per_min) WHERE zone_id = :id"), {"b": base_price, "k": price_per_km, "m": price_per_min, "id": zone_id})
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    return {"ok": True}


@app.delete('/zones/{zone_id}')
async def delete_zone(zone_id: int, db: Session = Depends(get_db)):
    try:
        db.execute(text("DELETE FROM zones WHERE id = :id"), {"id": zone_id})
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    return {"ok": True}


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
    end_loc = order_data.end_location
    order = Order(
        client_id=order_data.client_id,
        start_location=order_data.start_location.address,
        start_latitude=order_data.start_location.latitude,
        start_longitude=order_data.start_location.longitude,
        end_location=end_loc.address if end_loc else None,
        end_latitude=end_loc.latitude if end_loc else None,
        end_longitude=end_loc.longitude if end_loc else None,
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
    end_coords = None
    if order.end_latitude is not None and order.end_longitude is not None:
        end_coords = {
            "address": order.end_location,
            "latitude": order.end_latitude,
            "longitude": order.end_longitude
        }

    # Рассчитать цену для фиксированных поездок
    price = calculate_price(db, order.start_latitude, order.start_longitude,
                            order.end_latitude, order.end_longitude)
    
    background_tasks.add_task(send_order_event, order.id, start_coords, end_coords)

    # Вернуть ответ с рассчитанной ценой (если есть)
    response = {
        "id": order.id,
        "client_id": order.client_id,
        "status": order.status,
        "start_location": order.start_location,
        "end_location": order.end_location,
        "price": price
    }
    return response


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
