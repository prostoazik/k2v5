package main

import (
	"context"
	"log"
	"math"
	"net/http"
	"strconv"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/gorilla/websocket"
	"go.mongodb.org/mongo-driver/bson"
	"go.mongodb.org/mongo-driver/mongo"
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
			"location":   bson.M{"type": "Point", "coordinates": bson.A{req.Longitude, req.Latitude}},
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
		"message":   "Location updated successfully",
		"driver_id": req.DriverID,
		"latitude":  req.Latitude,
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

// GetNearbyDrivers возвращает список драйверов рядом с переданными координатами
func GetNearbyDrivers(c *gin.Context) {
	latStr := c.Query("lat")
	lonStr := c.Query("lon")
	radiusStr := c.DefaultQuery("radius_km", "5")

	if latStr == "" || lonStr == "" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "lat and lon are required"})
		return
	}

	lat, err := strconv.ParseFloat(latStr, 64)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid lat"})
		return
	}
	lon, err := strconv.ParseFloat(lonStr, 64)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid lon"})
		return
	}
	radiusKm, err := strconv.ParseFloat(radiusStr, 64)
	if err != nil || radiusKm <= 0 {
		radiusKm = 5
	}

	client := GetMongoClient()
	if client == nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "mongo client is not initialized"})
		return
	}

	collection := client.Database("geo_db").Collection("driver_locations")

	// Используем $geoNear для производительного поиска по 2dsphere индексу
	maxMeters := radiusKm * 1000.0
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	geoNearStage := bson.D{{"$geoNear", bson.D{
		{"near", bson.D{{"type", "Point"}, {"coordinates", bson.A{lon, lat}}}},
		{"distanceField", "dist.calculated"},
		{"spherical", true},
		{"maxDistance", maxMeters},
	}}}

	limitStage := bson.D{{"$limit", 50}}
	pipeline := mongo.Pipeline{geoNearStage, limitStage}

	cursor, err := collection.Aggregate(ctx, pipeline)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "failed to query drivers"})
		return
	}
	defer cursor.Close(ctx)

	var results []DriverLocationResponse
	for cursor.Next(ctx) {
		var doc bson.M
		if err := cursor.Decode(&doc); err != nil {
			continue
		}
		// Наполняем ответ
		driverID, _ := doc["driver_id"].(int64)
		if driverID == 0 {
			// Mongo may decode numbers as int32/float64
			if v, ok := doc["driver_id"].(int32); ok {
				driverID = int64(v)
			}
			if v, ok := doc["driver_id"].(float64); ok {
				driverID = int64(v)
			}
		}
		var latVal, lonVal float64
		if loc, ok := doc["location"].(bson.M); ok {
			if coords, ok2 := loc["coordinates"].(bson.A); ok2 && len(coords) >= 2 {
				if lonf, ok3 := coords[0].(float64); ok3 {
					lonVal = lonf
				}
				if latf, ok3 := coords[1].(float64); ok3 {
					latVal = latf
				}
			}
		} else {
			if lf, ok := doc["latitude"].(float64); ok {
				latVal = lf
			}
			if lf, ok := doc["longitude"].(float64); ok {
				lonVal = lf
			}
		}

		updatedAtStr := ""
		if ua, ok := doc["updated_at"].(time.Time); ok {
			updatedAtStr = ua.Format(time.RFC3339)
		}

		results = append(results, DriverLocationResponse{
			DriverID:  driverID,
			Latitude:  latVal,
			Longitude: lonVal,
			UpdatedAt: updatedAtStr,
		})
	}

	c.JSON(http.StatusOK, results)
}

// haversineDistanceKm вычисляет расстояние между двумя координатами в километрах
func haversineDistanceKm(lat1, lon1, lat2, lon2 float64) float64 {
	const R = 6371.0 // радиус Земли в км
	toRad := func(deg float64) float64 { return deg * (math.Pi / 180.0) }
	dLat := toRad(lat2 - lat1)
	dLon := toRad(lon2 - lon1)
	a := math.Sin(dLat/2)*math.Sin(dLat/2) +
		math.Cos(toRad(lat1))*math.Cos(toRad(lat2))*math.Sin(dLon/2)*math.Sin(dLon/2)
	c := 2 * math.Atan2(math.Sqrt(a), math.Sqrt(1-a))
	return R * c
}
