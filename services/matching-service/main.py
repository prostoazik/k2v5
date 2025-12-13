import os
import time
import json
import logging
import signal
from typing import Optional

import requests
from kafka import KafkaConsumer, KafkaProducer

KAFKA_BROKER_URL = os.getenv("KAFKA_BROKER_URL", "kafka:29092")
GEO_SERVICE_URL = os.getenv("GEO_SERVICE_URL", "http://geo-service:8001")
TOPIC = os.getenv("MATCHING_TOPIC", "ORDER_CREATED")
MATCHED_TOPIC = os.getenv("MATCHED_TOPIC", "ORDER_MATCHED")
GROUP_ID = os.getenv("MATCHING_GROUP_ID", "matching-service")


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("matching-service")


def get_nearby_drivers(lat: float, lon: float, session: requests.Session) -> Optional[object]:
    try:
        url = f"{GEO_SERVICE_URL.rstrip('/')}/drivers/nearby?lat={lat}&lon={lon}"
        logger.debug("Querying Geo-Service: %s", url)
        resp = session.get(url, timeout=5)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        logger.exception("Failed to query Geo-Service")
        return None


def extract_coordinates(payload: dict) -> Optional[tuple]:
    start = payload.get("start_location") or payload.get("start") or payload.get("pickup_location")
    if not start:
        return None

    if isinstance(start, dict):
        coords = start.get("coordinates") or start.get("coords")
    else:
        coords = start

    if not coords or not isinstance(coords, (list, tuple)) or len(coords) < 2:
        return None

    lon, lat = coords[0], coords[1]
    try:
        return float(lat), float(lon)
    except Exception:
        return None


def handle_message(msg, session: requests.Session):
    try:
        raw = msg.value
        if isinstance(raw, (bytes, bytearray)):
            data = json.loads(raw.decode("utf-8"))
        elif isinstance(raw, str):
            data = json.loads(raw)
        else:
            data = raw if isinstance(raw, dict) else None
    except Exception:
        logger.exception("Failed to parse message value")
        return None

    if not isinstance(data, dict):
        logger.warning("Message payload is not a JSON object; skipping")
        return None

    coords = extract_coordinates(data)
    if not coords:
        logger.warning("No valid start coordinates in message: %s", data)
        return None

    lat, lon = coords
    drivers = get_nearby_drivers(lat, lon, session)
    if drivers is None:
        logger.warning("Geo-Service lookup failed for %s,%s", lat, lon)
        return None

    count = len(drivers) if isinstance(drivers, list) else 0
    logger.info("Found %d nearby drivers for order at %s,%s", count, lat, lon)

    if isinstance(drivers, list) and drivers:
        driver = drivers[0]
        driver_id = driver.get('id') if isinstance(driver, dict) else None
        return {
            'order_id': data.get('order_id') or data.get('id'),
            'driver_id': driver_id,
            'driver': driver,
            'pickup': {'lat': lat, 'lon': lon}
        }

    return None


def main():
    stop = False

    def _stop(signum, frame):
        nonlocal stop
        logger.info("Received signal %s, shutting down...", signum)
        stop = True

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    session = requests.Session()
    producer = None

    while not stop:
        consumer = None
        try:
            producer = KafkaProducer(bootstrap_servers=[KAFKA_BROKER_URL], value_serializer=lambda v: json.dumps(v).encode('utf-8'))
            consumer = KafkaConsumer(
                TOPIC,
                bootstrap_servers=[KAFKA_BROKER_URL],
                group_id=GROUP_ID,
                auto_offset_reset="earliest",
                enable_auto_commit=True,
            )
            logger.info("Connected to Kafka %s, listening to %s", KAFKA_BROKER_URL, TOPIC)

            while not stop:
                records = consumer.poll(timeout_ms=1000)
                if stop:
                    break
                for tp, msgs in records.items():
                    for msg in msgs:
                        try:
                            match = handle_message(msg, session)
                            if match and producer is not None:
                                try:
                                    producer.send(MATCHED_TOPIC, value=match)
                                    producer.flush()
                                    logger.info("Published match for order %s to %s", match.get('order_id'), MATCHED_TOPIC)
                                except Exception:
                                    logger.exception("Failed to publish ORDER_MATCHED")
                        except Exception:
                            logger.exception("Unhandled error processing message")

        except Exception:
            logger.exception("Kafka consumer error — will retry in 5s")
            time.sleep(5)
        finally:
            try:
                if consumer is not None:
                    consumer.close()
            except Exception:
                logger.exception("Error closing Kafka consumer")

            try:
                if producer is not None:
                    producer.close()
            except Exception:
                logger.exception("Error closing Kafka producer")

    logger.info("Matching service stopped")


if __name__ == "__main__":
    main()
