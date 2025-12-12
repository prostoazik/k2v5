# Этап 1: Сборка (Debian-based)
FROM golang:1.21 AS builder

# Установить рабочую директорию
WORKDIR /app

# Установить зависимости для сборки (git, build tools и librdkafka)
RUN apt-get update && \
	apt-get install -y --no-install-recommends \
		git \
		build-essential \
		pkg-config \
		librdkafka-dev \
		librdkafka1 \
		ca-certificates \
		wget && \
	rm -rf /var/lib/apt/lists/*

# Скопировать go.mod и go.sum
COPY go.mod go.sum ./

# Загрузить зависимости
RUN go mod download

# Скопировать весь исходный код
COPY . .

# Скомпилировать приложение (CGO включён для сборки confluent-kafka-go)
# Без специальных флагов; на Debian CGO и системная librdkafka используются по умолчанию
RUN GOOS=linux go build -a -installsuffix cgo -o geo-service .

# Этап 2: Runtime образ (Debian-based)
FROM debian:stable-slim

# Установить ca-certificates и системную librdkafka
RUN apt-get update && \
	apt-get install -y --no-install-recommends \
		ca-certificates \
		librdkafka1 && \
	rm -rf /var/lib/apt/lists/*

# Установить рабочую директорию
WORKDIR /app

# Скопировать скомпилированный бинарник из этапа сборки
COPY --from=builder /app/geo-service .

# Открыть порт 8001
EXPOSE 8001

# Команда для запуска приложения
CMD ["./geo-service"]
