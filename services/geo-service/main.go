package main

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"os"
	"time"

	"github.com/confluentinc/confluent-kafka-go/kafka"
	"github.com/gin-gonic/gin"
	"go.mongodb.org/mongo-driver/bson"
)

// StartKafkaConsumer подключается к Kafka и потребляет сообщения из TOPIC ORDER_CREATED
func StartKafkaConsumer(brokers string) {
	log.Printf("Connecting to Kafka brokers: %s", brokers)

	c, err := kafka.NewConsumer(&kafka.ConfigMap{
		"bootstrap.servers": brokers,
		"group.id":          "geo-service-group",
		"auto.offset.reset": "earliest",
	})
	if err != nil {
		log.Printf("Failed to create Kafka consumer: %v", err)
		return
	}

	if err := c.Subscribe("ORDER_CREATED", nil); err != nil {
		log.Printf("Failed to subscribe to topic ORDER_CREATED: %v", err)
		_ = c.Close()
		return
	}

	log.Println("✓ Kafka consumer started, subscribed to ORDER_CREATED")

	for {
		msg, err := c.ReadMessage(-1)
		if err != nil {
			// Consumer error
			log.Printf("Kafka consumer error: %v", err)
			time.Sleep(1 * time.Second)
			continue
		}

		log.Printf("Received message from topic %s: %s", *msg.TopicPartition.Topic, string(msg.Value))

		// Попытаться сохранить сообщение в MongoDB
		if err := saveOrderEvent(msg.Value); err != nil {
			log.Printf("Failed to save order event: %v", err)
		} else {
			log.Printf("Order event saved successfully")
		}
	}
}

// saveOrderEvent сохраняет сырое сообщение события в коллекцию order_events
func saveOrderEvent(raw []byte) error {
	client := GetMongoClient()
	if client == nil {
		return fmt.Errorf("mongo client is nil")
	}

	var payload map[string]interface{}
	if err := json.Unmarshal(raw, &payload); err != nil {
		// Если не JSON, сохраняем как поле raw
		payload = map[string]interface{}{"raw": string(raw)}
	}

	payload["received_at"] = time.Now().UTC()

	collection := client.Database("geo_db").Collection("order_events")
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	_, err := collection.InsertOne(ctx, bson.M(payload))
	return err
}

func main() {
	// Загрузить конфигурацию
	config := LoadConfig()

	// Инициализировать MongoDB
	if err := InitMongoDB(config.MongoURI); err != nil {
		log.Fatalf("Failed to initialize MongoDB: %v", err)
	}
	defer CloseMongoDB()

	// Запустить Kafka consumer в отдельной горутине
	kafkaBrokers := os.Getenv("KAFKA_BROKER")
	if kafkaBrokers == "" {
		kafkaBrokers = "kafka:9092"
	}
	go StartKafkaConsumer(kafkaBrokers)

	// Инициализировать WebSocket hub
	wsHub = NewHub()
	go wsHub.Run()

	// Создать Gin роутер
	router := gin.Default()

	// Логирование
	log.Println("Starting Geo Service...")

	// Маршруты
	router.GET("/health", HealthHandler)
	router.PUT("/drivers/location", UpdateDriverLocation)
	router.GET("/drivers/nearby", GetNearbyDrivers)
	router.GET("/ws/drivers", WebSocketHandler)

	// Запустить сервер
	addr := fmt.Sprintf("0.0.0.0:%s", config.Port)
	log.Printf("✓ Geo Service running on %s", addr)
	if err := router.Run(addr); err != nil {
		log.Fatalf("Server failed: %v", err)
	}
}
