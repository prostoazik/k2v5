# Примеры использования Geo Service

## Обновление местоположения водителя

```bash
curl -X PUT http://localhost:8000/drivers/location \
  -H "Content-Type: application/json" \
  -d '{
    "driver_id": 1,
    "latitude": 55.7539,
    "longitude": 37.6208
  }'
```

## Проверка здоровья

```bash
curl http://localhost:8000/health
```

## WebSocket подключение (используя wscat)

```bash
# Установить wscat
npm install -g wscat

# Подключиться к WebSocket
wscat -c ws://localhost:8000/ws/drivers
```

## WebSocket подключение (Python)

```python
import asyncio
import websockets
import json

async def listen():
    uri = "ws://localhost:8000/ws/drivers"
    async with websockets.connect(uri) as websocket:
        while True:
            try:
                message = await websocket.recv()
                print("Received:", json.loads(message))
            except Exception as e:
                print(f"Error: {e}")
                break

asyncio.run(listen())
```

## WebSocket подключение (Node.js)

```javascript
const WebSocket = require('ws');

const ws = new WebSocket('ws://localhost:8000/ws/drivers');

ws.on('open', () => {
  console.log('Connected to WebSocket');
});

ws.on('message', (data) => {
  console.log('Received:', JSON.parse(data));
});

ws.on('close', () => {
  console.log('WebSocket closed');
});

ws.on('error', (error) => {
  console.error('WebSocket error:', error);
});
```
