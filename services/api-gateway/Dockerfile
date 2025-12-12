# СТАДИЯ 1: Установка зависимостей в отдельный временный каталог
FROM node:20-alpine AS builder

WORKDIR /tmp
COPY package.json ./
RUN npm install

# СТАДИЯ 2: Создание финального образа
FROM node:20-alpine

# Устанавливаем рабочий каталог, куда копируется код и зависимости
WORKDIR /app

# Копируем установленные зависимости из builder в финальный образ
# Это надежно переносит node_modules
COPY --from=builder /tmp/node_modules /app/node_modules

# Копируем основной код приложения
COPY . .

EXPOSE 8080

CMD [ "node", "index.js" ]