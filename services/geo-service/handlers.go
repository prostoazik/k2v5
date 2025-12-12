package main

import (
	"context"
	"log"
	"net/http"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/gorilla/websocket"
	"go.mongodb.org/mongo-driver/bson"
	"go.mongodb.org/mongo-driver/mongo/options"
)

var wsUpgrader = websocket.Upgrader{
	CheckOrigin: func(r *http.Request) bool {
		return true // В production нужно правильно проверять origin
	},
}

// HealthHandler проверка здоровья сервиса
func HealthHandler(c *gin.Context) {
	c.JSON(http.StatusOK, HealthResponse{
		Status:  "healthy",
		Service: "geo-service",
	})
}

// UpdateDriverLocation обновляет местоположение водителя в MongoDB
func UpdateDriverLocation(c *gin.Context) {
	var req UpdateLocationRequest

	// Парсить JSON из тела запроса
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	client := GetMongoClient()
	collection := client.Database("geo_db").Collection("driver_locations")

	// Подготовить документ для обновления
	filter := bson.M{"driver_id": req.DriverID}
	update := bson.M{
		"$set": bson.M{
			"driver_id":  req.DriverID,
			"latitude":   req.Latitude,
			"longitude":  req.Longitude,
			"updated_at": time.Now(),
		},
	}

	// Вставить или обновить документ
	opts := options.Update().SetUpsert(true)
	result, err := collection.UpdateOne(context.Background(), filter, update, opts)
	if err != nil {
		log.Printf("Failed to update driver location: %v", err)
		c.JSON(http.StatusInternalServerError, gin.H{"error": "Failed to update location"})
		return
	}

	log.Printf("Updated driver %d location. Matched: %d, Modified: %d, Upserted: %d",
		req.DriverID, result.MatchedCount, result.ModifiedCount, result.UpsertedCount)

	// Подготовить объект для рассылки в WebSocket клиентам
	driverLoc := DriverLocation{
		DriverID:  req.DriverID,
		Latitude:  req.Latitude,
		Longitude: req.Longitude,
		UpdatedAt: time.Now(),
	}

	// Отправить в wsHub для широковещательной рассылки
	if wsHub != nil {
		select {
		case wsHub.Broadcast <- driverLoc:
			log.Printf("Broadcasted driver %d location to wsHub", req.DriverID)
		default:
			// Если канал занят, не блокируем основной поток — логируем
			log.Printf("wsHub broadcast full, skipping broadcast for driver %d", req.DriverID)
		}
	}

	c.JSON(http.StatusOK, gin.H{
		"message": "Location updated successfully",
		"driver_id": req.DriverID,
		"latitude": req.Latitude,
		"longitude": req.Longitude,
	})
}

// WebSocketHandler обработчик WebSocket для реального времени
func WebSocketHandler(c *gin.Context) {
	conn, err := wsUpgrader.Upgrade(c.Writer, c.Request, nil)
	if err != nil {
		log.Printf("WebSocket upgrade error: %v", err)
		return
	}

	client := &Client{
		hub:  wsHub,
		conn: conn,
		send: make(chan interface{}, 16),
	}

	// Register client
	wsHub.Register <- client

	// Start writer
	go client.WritePump()

	// Read loop (we only read to detect close from client)
	for {
		_, _, err := conn.ReadMessage()
		if err != nil {
			if websocket.IsUnexpectedCloseError(err, websocket.CloseGoingAway, websocket.CloseAbnormalClosure) {
				log.Printf("WebSocket error: %v", err)
			}
			break
		}
	}

	// On exit unregister (WritePump will cleanup)
	wsHub.Unregister <- client
}
