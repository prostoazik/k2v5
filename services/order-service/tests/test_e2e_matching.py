import time
import json
import subprocess
import requests

API_ORDER = "http://localhost:8000"
API_USER = "http://localhost:8081"
API_GEO = "http://localhost:8001"


def wait_for(url, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = requests.get(url, timeout=2)
            if r.status_code < 500:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def test_e2e_matching_flow():
    assert wait_for(f"{API_ORDER}/ready", 30), "order-service not ready"
    assert wait_for(f"{API_USER}/ready", 30), "user-service not ready"
    assert wait_for(f"{API_GEO}/health", 60), "geo-service not ready"

    # 1) Создать водителя
    driver_payload = {"name": "e2e-driver", "phone": "+70000000001", "wallet": 0}
    r = requests.post(f"{API_USER}/drivers", json=driver_payload, timeout=5)
    assert r.status_code == 200, r.text
    driver = r.json()
    driver_id = driver["id"] if isinstance(driver, dict) else driver.get("id")

    # 2) Обновить локацию водителя в Geo-Service
    loc_payload = {"driver_id": driver_id, "latitude": 55.75, "longitude": 37.62}
    r = requests.put(f"{API_GEO}/drivers/location", json=loc_payload, timeout=5)
    assert r.status_code == 200, r.text

    # 3) Создать заказ рядом с водителем
    order_payload = {
        "client_id": 1,
        "start_location": {"address": "near-driver", "latitude": 55.75, "longitude": 37.62},
        "end_location": {"address": "dest", "latitude": 55.76, "longitude": 37.63}
    }
    r = requests.post(f"{API_ORDER}/orders", json=order_payload, timeout=5)
    assert r.status_code == 200, r.text
    order = r.json()
    order_id = order.get("id")

    # 4) Подождать немного и прочитать сообщение из топика ORDER_MATCHED через kafka-console-consumer внутри контейнера
    time.sleep(3)

    cmd = (
        "docker exec infra-kafka-1 bash -lc '" \
        "kafka-console-consumer --bootstrap-server localhost:9092 --topic ORDER_MATCHED --from-beginning " \
        "--max-messages 1 --timeout-ms 10000'"
    )
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    assert res.returncode == 0, f"kafka consumer failed: {res.stderr}"
    out = res.stdout.strip()
    assert out, "no message consumed from ORDER_MATCHED"

    # kafka-console-consumer may print the raw JSON message — убедимся, что в нём есть order_id и driver_id
    try:
        msg = json.loads(out.splitlines()[-1])
    except Exception:
        # Если не удалось распарсить — просто проверим наличие текста
        assert str(order_id) in out or 'ORDER_MATCHED' in out
        return

    assert str(order_id) in str(msg.get('order_id')) or msg.get('order_id') == order_id
    assert 'driver_id' in msg
