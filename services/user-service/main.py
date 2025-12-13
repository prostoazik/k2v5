import os
import time
import psycopg2
from psycopg2 import extras
from fastapi import FastAPI, HTTPException, Body
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel

# --- НАСТРОЙКИ ---
# Если IP из шага 476 работает лучше - используйте его, иначе 'postgres'
DB_HOST = os.getenv('DB_HOST', 'postgres') 
DB_NAME = os.getenv('DB_NAME', 'users_db')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'postgres')

class UserCreate(BaseModel):
    username: str
    email: str
    role: str

class User(UserCreate):
    id: int


class DriverCreate(BaseModel):
    name: str
    phone: str | None = None
    wallet: float | None = 0.0


class Driver(DriverCreate):
    id: int

def get_db_connection(db_name=None):
    return psycopg2.connect(
        host=DB_HOST,
        database=db_name or DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        connect_timeout=10,
        sslmode='disable' # Важно для Codespaces
    )

def initialize_db_blocking():
    # flush=True заставляет текст появиться в консоли немедленно
    print("--- НАЧАЛО ИНИЦИАЛИЗАЦИИ БД ---", flush=True)
    
    # 1. Создание БД
    conn = None
    try:
        print(f"Подключение к postgres на {DB_HOST}...", flush=True)
        conn = get_db_connection(db_name='postgres')
        conn.autocommit = True
        cur = conn.cursor()
        
        cur.execute(f"SELECT 1 FROM pg_database WHERE datname = '{DB_NAME}'")
        if not cur.fetchone():
            print(f"Создание базы данных {DB_NAME}...", flush=True)
            cur.execute(f'CREATE DATABASE "{DB_NAME}" OWNER "{DB_USER}"')
        else:
            print(f"База данных {DB_NAME} уже существует.", flush=True)
            
        cur.close()
        conn.close()
        
        # 2. Создание таблицы
        print(f"Подключение к {DB_NAME} для создания таблиц...", flush=True)
        conn = get_db_connection()
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(255) UNIQUE NOT NULL,
                email VARCHAR(255) NOT NULL,
                role VARCHAR(50) NOT NULL
            );
        """)
        # Таблица драйверов с кошельком
        cur.execute("""
            CREATE TABLE IF NOT EXISTS drivers (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                phone VARCHAR(50),
                wallet_balance NUMERIC(12,2) NOT NULL DEFAULT 0.00
            );
        """)
        print("Таблица users готова.", flush=True)
        cur.close()
        conn.close()
        print("--- ИНИЦИАЛИЗАЦИЯ УСПЕШНА ---", flush=True)
        
    except Exception as e:
        print(f"!!! ОШИБКА ИНИЦИАЛИЗАЦИИ: {e}", flush=True)
        # Не скрываем ошибку, пусть видно в логах
    finally:
        if conn and not conn.closed:
            conn.close()

def _create_user_blocking(user: UserCreate):
    print(f"Попытка создать пользователя {user.username}...", flush=True)
    conn = get_db_connection()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(
            "INSERT INTO users (username, email, role) VALUES (%s, %s, %s) RETURNING id",
            (user.username, user.email, user.role)
        )
        new_id = cur.fetchone()['id']
        conn.commit()
        print("Пользователь создан успешно.", flush=True)
        return User(id=new_id, **user.dict())
    except Exception as e:
        conn.rollback()
        print(f"Ошибка SQL: {e}", flush=True)
        raise e
    finally:
        conn.close()


def _create_driver_blocking(driver: DriverCreate):
    conn = get_db_connection()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(
            "INSERT INTO drivers (name, phone, wallet_balance) VALUES (%s, %s, %s) RETURNING id",
            (driver.name, driver.phone, driver.wallet or 0.0)
        )
        new_id = cur.fetchone()['id']
        conn.commit()
        return Driver(id=new_id, **driver.dict())
    except Exception as e:
        conn.rollback()
        print(f"Error creating driver: {e}", flush=True)
        raise e
    finally:
        conn.close()


def _list_drivers_blocking():
    conn = get_db_connection()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT id, name, phone, wallet_balance as wallet FROM drivers ORDER BY id DESC")
        rows = cur.fetchall()
        return rows
    finally:
        conn.close()


def _get_driver_blocking(driver_id: int):
    conn = get_db_connection()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT id, name, phone, wallet_balance as wallet FROM drivers WHERE id = %s", (driver_id,))
        row = cur.fetchone()
        return row
    finally:
        conn.close()


def _update_driver_blocking(driver_id: int, payload: dict):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        fields = []
        values = []
        for k in ('name', 'phone'):
            if k in payload:
                fields.append(f"{k} = %s")
                values.append(payload[k])
        if fields:
            values.append(driver_id)
            cur.execute(f"UPDATE drivers SET {', '.join(fields)} WHERE id = %s", tuple(values))
            conn.commit()
        return _get_driver_blocking(driver_id)
    finally:
        conn.close()


def _delete_driver_blocking(driver_id: int):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM drivers WHERE id = %s", (driver_id,))
        conn.commit()
        return True
    finally:
        conn.close()


def _modify_driver_wallet_blocking(driver_id: int, delta: float):
    conn = get_db_connection()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT wallet_balance FROM drivers WHERE id = %s", (driver_id,))
        row = cur.fetchone()
        if not row:
            return None
        new_balance = float(row['wallet_balance']) + float(delta)
        cur.execute("UPDATE drivers SET wallet_balance = %s WHERE id = %s", (new_balance, driver_id))
        conn.commit()
        return {"driver_id": driver_id, "wallet": new_balance}
    finally:
        conn.close()

app = FastAPI()


@app.middleware("http")
async def log_requests(request, call_next):
    print(f"[user-service] incoming {request.method} {request.url.path}")
    resp = await call_next(request)
    return resp

@app.on_event("startup")
async def startup_event():
    # КРИТИЧНО: await гарантирует, что мы ждем завершения
    await run_in_threadpool(initialize_db_blocking)

@app.get("/health")
def health_check():
    """Проверка здоровья сервиса (базовая)"""
    return {"status": "healthy", "service": "user-service"}


@app.get("/ready")
def readiness_check():
    """Проверка готовности сервиса (включая зависимости)"""
    try:
        conn = get_db_connection()
        conn.close()
    except Exception as e:
        return {"status": "not_ready", "reason": f"Database not available: {e}"}, 503
    
    return {
        "status": "ready",
        "service": "user-service",
        "database": "available"
    }

@app.post("/users", response_model=User)
async def create_user(user: UserCreate):
    return await run_in_threadpool(_create_user_blocking, user)

@app.get("/users")
def get_users():
    return [] # Заглушка для теста


# Drivers CRUD
@app.post('/drivers', response_model=Driver)
async def create_driver(driver: DriverCreate):
    return await run_in_threadpool(_create_driver_blocking, driver)


@app.get('/drivers')
async def list_drivers():
    return await run_in_threadpool(_list_drivers_blocking)


@app.get('/drivers/{driver_id}')
async def get_driver(driver_id: int):
    d = await run_in_threadpool(_get_driver_blocking, driver_id)
    if not d:
        raise HTTPException(status_code=404, detail='Driver not found')
    return d


@app.put('/drivers/{driver_id}')
async def update_driver(driver_id: int, payload: dict = Body(...)):
    d = await run_in_threadpool(_update_driver_blocking, driver_id, payload)
    if not d:
        raise HTTPException(status_code=404, detail='Driver not found')
    return d


@app.delete('/drivers/{driver_id}')
async def delete_driver(driver_id: int):
    ok = await run_in_threadpool(_delete_driver_blocking, driver_id)
    if not ok:
        raise HTTPException(status_code=404, detail='Driver not found')
    return {"ok": True}


@app.post('/drivers/{driver_id}/wallet')
async def modify_wallet(driver_id: int, body: dict = Body(...)):
    # body: {"delta": float}
    delta = float(body.get('delta', 0))
    res = await run_in_threadpool(_modify_driver_wallet_blocking, driver_id, delta)
    if res is None:
        raise HTTPException(status_code=404, detail='Driver not found')
    return res