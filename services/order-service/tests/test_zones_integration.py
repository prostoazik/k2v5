import time
import requests

API = "http://localhost:8000"


def wait_for_service(url, timeout=30):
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


def test_zones_crud():
    assert wait_for_service(f"{API}/ready", timeout=30), "Order service not ready"

    payload = {
        "name": "integration-zone",
        "polygon": {"type": "Polygon", "coordinates": [[[37.59,55.74],[37.61,55.74],[37.61,55.76],[37.59,55.76],[37.59,55.74]]]},
        "base_price": 123.0,
        "price_per_km": 10.0,
        "price_per_min": 1.0
    }

    r = requests.post(f"{API}/zones", json=payload, timeout=5)
    assert r.status_code == 200, r.text
    data = r.json()
    zone_id = data.get("id")
    assert zone_id is not None

    r = requests.get(f"{API}/zones/{zone_id}", timeout=5)
    assert r.status_code == 200
    z = r.json()
    assert z["name"].startswith("integration-zone") or z["name"] == "integration-zone"

    # cleanup
    r = requests.delete(f"{API}/zones/{zone_id}", timeout=5)
    assert r.status_code == 200
