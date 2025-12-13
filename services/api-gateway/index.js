const express = require('express');
const http = require('http'); // Используем чистый модуль http
// const { createProxyMiddleware } = require('http-proxy-middleware'); // <-- Удаляем эту библиотеку

const app = express();
const PORT = 8080;

// Убедимся, что тело запросов JSON парсится
app.use(express.json());

// --- Функция для чистого проксирования ---
const proxyToService = (targetHost, targetPort = 5000, prefixToStrip = '') => (req, res) => {
    console.log('[Gateway] incoming', req.method, req.originalUrl, req.url)
    // 1. Настройка параметров исходящего запроса
    // Строим путь надёжно из baseUrl + path, включая query string
    const base = req.baseUrl || '';
    const p = req.path || '';
    let path = base + p;
    if (!path) path = '/';
    // Добавим query string если есть
    if (req.originalUrl && req.originalUrl.includes('?')) {
        const qs = req.originalUrl.split('?')[1];
        if (qs && qs.length > 0) path = path + '?' + qs;
    }
    // Если передан prefixToStrip — удалим его от начала пути
    if (prefixToStrip) {
        try { path = path.replace(new RegExp('^' + prefixToStrip), '') } catch (e) { /* ignore */ }
        if (!path) path = '/';
    }
    // Нормализуем путь: убираем лишние завершающие слеши (FastAPI/Starlette может отдавать редиректы)
    if (path.length > 1 && path.endsWith('/')) {
        path = path.replace(/\/+$/, '');
        if (!path) path = '/';
    }
    console.log('[Gateway] proxying', req.method, path, '->', targetHost + ':' + targetPort)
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
    console.log('[Gateway] forwarding options:', JSON.stringify({ hostname: options.hostname, port: options.port, path: options.path, method: options.method }))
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
    try {
        if (req.body && Object.keys(req.body).length > 0) {
            const bodyStr = JSON.stringify(req.body);
            proxyReq.setHeader('Content-Type', 'application/json');
            proxyReq.setHeader('Content-Length', Buffer.byteLength(bodyStr));
            proxyReq.write(bodyStr);
            proxyReq.end();
        } else {
            // Для запросов без JSON-тукста — пробуем поток (если тело уже прочитано express, pipe не поможет)
            proxyReq.end();
        }
    } catch (err) {
        proxyReq.end();
    }
};


// --- Конфигурация маршрутизации ---

// 1. Маршруты для пользователей (User Service)
app.use('/users', proxyToService('user-service', 5000, '/users'));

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

// `/drivers/nearby` -> geo-service (nearby search)
app.use('/drivers/nearby', proxyToService('geo-service', 8001));

// Общие драйверские CRUD маршруты -> user-service
app.use('/drivers', proxyToService('user-service', 5000));

// Панель администратора (frontend dev server)
app.use('/admin', proxyToService('admin-panel', 3000, '/admin'));

// Диспетчерская панель
app.use('/dispatcher', proxyToService('dispatcher-panel', 3001, '/dispatcher'));

// Оставим место для других сервисов (matching, user-admin и т.д.)
app.use('/matching', proxyToService('matching-service', 9000, '/matching'));


// 4. Health Check для самого шлюза
app.get('/gateway-health', (req, res) => {
    res.json({ status: 'ok', services: ['user', 'order', 'geo'] });
});


// Запуск сервера
app.listen(PORT, () => {
    console.log(`[Gateway] API Gateway запущен на порту ${PORT}`);
    console.log(`[Gateway] Доступные маршруты: /users, /orders, /geo`);
});