import json
import asyncio
import logging
from aiokafka import AIOKafkaProducer
from config import settings
import sys

print("kafka_producer loaded", file=sys.stderr)

logger = logging.getLogger(__name__)

kafka_producer: AIOKafkaProducer = None
kafka_available: bool = True


async def init_kafka():
    """Инициализировать Kafka producer с retry/backoff логикой"""
    global kafka_producer
    global kafka_available
    
    print("Starting init_kafka", flush=True)
    
    max_retries = 3
    base_delay = 1  # начальная задержка в секундах
    max_delay = 10  # максимальная задержка в секундах
    
    for attempt in range(max_retries):
        try:
            logger.info(f"Attempting to connect to Kafka (attempt {attempt + 1}/{max_retries})...")
            kafka_producer = AIOKafkaProducer(
                bootstrap_servers=settings.KAFKA_BROKER,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                request_timeout_ms=5000  # 5s timeout per request
            )
            await asyncio.wait_for(kafka_producer.start(), timeout=10)
            logger.info("✓ Kafka producer initialized successfully")
            kafka_available = True
            return
        except Exception as e:
            logger.warning(f"Failed to connect to Kafka: {e}")
            if kafka_producer:
                try:
                    await kafka_producer.stop()
                except:
                    pass
                kafka_producer = None
            
            if attempt < max_retries - 1:
                # exponential backoff: 1s, 2s, 4s (capped at max_delay)
                delay = min(base_delay * (2 ** attempt), max_delay)
                logger.info(f"Retrying in {delay}s...")
                await asyncio.sleep(delay)
            else:
                logger.error("Failed to initialize Kafka after all retries. Service will continue without Kafka.")
                kafka_available = False
                return


async def close_kafka():
    """Закрыть Kafka producer"""
    global kafka_producer
    if kafka_producer:
        await kafka_producer.stop()


async def send_order_created_event(order_id: int, start_coords: dict, end_coords: dict):
    """Отправить событие создания заказа в Kafka"""
    if not kafka_producer:
        return
    
    message = {
        "order_id": order_id,
        "start_location": start_coords,
        "end_location": end_coords,
        "event_type": "ORDER_CREATED"
    }
    
    await kafka_producer.send_and_wait("ORDER_CREATED", message)
