const express = require('express');
const http = require('http'); // Используем чистый модуль http
// const { createProxyMiddleware } = require('http-proxy-middleware'); // <-- Удаляем эту библиотеку

const app = express();
const PORT = 8080;

// Убедимся, что тело запросов JSON парсится
app.use(express.json());

// --- Функция для чистого проксирования ---
const proxyToService = (targetHost, targetPort = 5000, prefixToStrip = '') => (req, res) => {
    // 1. Настройка параметров исходящего запроса
    // Use originalUrl to preserve full path including mount prefix
    let path = req.originalUrl || req.url || '/';
    if (prefixToStrip) {
        try { path = path.replace(new RegExp('^' + prefixToStrip), '') } catch (e) { /* ignore */ }
        if (!path) path = '/';
    }
    const options = {
        hostname: targetHost,
        port: targetPort,
        path: path,           // Передаем (возможно) переписанный путь запроса
        method: req.method,
        // Копируем входные заголовки, но явно контролируем Host/Connection
        headers: Object.assign({}, req.headers),
        agent: false             // Отключаем Keep-Alive, чтобы избежать таймаутов
    };

    // Гарантируем корректные заголовки для FastAPI/Uvicorn
    options.headers['Host'] = `${targetHost}:${targetPort}`;
    options.headers['Connection'] = 'close';
    // Удаляем потенциально проблемные заголовки, которые могут сломать парсер
    delete options.headers['content-length'];
    delete options.headers['transfer-encoding'];

    // 2. Создание исходящего запроса
    const proxyReq = http.request(options, (proxyRes) => {
        // Установка заголовков ответа
        res.writeHead(proxyRes.statusCode, proxyRes.headers);
        // Передача тела ответа клиенту
        proxyRes.pipe(res, { end: true });
    });

    // 3. Обработка ошибок (те, которые мы видели как (52))
    proxyReq.on('error', (err) => {
        console.error(`[Proxy Error to ${targetHost}]:`, err.message);
        // Отправка клиенту статуса 503 или 504 при ошибке
        res.status(504).send({ detail: `Gateway Timeout or Proxy Error: ${err.code}` });
    });

    // 4. Передача тела запроса
    if (req.body && Object.keys(req.body).length > 0) {
        // Записываем тело запроса в поток прокси
        proxyReq.write(JSON.stringify(req.body));
    }
    
    proxyReq.end(); // Отправка запроса
};


// --- Конфигурация маршрутизации ---

// 1. Маршруты для пользователей (User Service) — используем чистый http-прокси
const userServiceProxy = proxyToService('user-service', 5000);
app.post('/users', userServiceProxy);
app.get('/users', userServiceProxy);

// 2. Маршруты для заказов (Order Service)
// ПРИМЕЧАНИЕ: Здесь нужно будет добавить логику pathRewrite, если потребуется.
// Для простоты пока оставляем старую логику проксирования для других сервисов
// или переписываем их под чистый http.

// ВРЕМЕННО ОСТАВЛЯЕМ СТАРУЮ ЛОГИКУ ДЛЯ ДРУГИХ СЕРВИСОВ, 
// чтобы не усложнять, пока мы чиним /users

// 2. Маршруты для заказов (Order Service)
app.use('/orders', proxyToService('order-service', 8000, '/orders'));


// 3. Маршруты для гео-данных (Geo Service)
app.use('/geo', proxyToService('geo-service', 8001, '/geo'));


// 4. Health Check для самого шлюза
app.get('/gateway-health', (req, res) => {
    res.json({ status: 'ok', services: ['user', 'order', 'geo'] });
});


// Запуск сервера
app.listen(PORT, () => {
    console.log(`[Gateway] API Gateway запущен на порту ${PORT}`);
    console.log(`[Gateway] Доступные маршруты: /users, /orders, /geo`);
});