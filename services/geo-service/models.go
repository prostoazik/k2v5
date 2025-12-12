package main

import (
	"time"

	"go.mongodb.org/mongo-driver/bson/primitive"
)

// DriverLocation представляет последнее известное местоположение водителя
type DriverLocation struct {
	ID        primitive.ObjectID `bson:"_id,omitempty" json:"id"`
	DriverID  int64              `bson:"driver_id" json:"driver_id"`
	Latitude  float64            `bson:"latitude" json:"latitude"`
	Longitude float64            `bson:"longitude" json:"longitude"`
	UpdatedAt time.Time          `bson:"updated_at" json:"updated_at"`
}

// UpdateLocationRequest структура для входящего запроса
type UpdateLocationRequest struct {
	DriverID  int64   `json:"driver_id" binding:"required"`
	Latitude  float64 `json:"latitude" binding:"required"`
	Longitude float64 `json:"longitude" binding:"required"`
}

// DriverLocationResponse структура для ответа
type DriverLocationResponse struct {
	DriverID  int64   `json:"driver_id"`
	Latitude  float64 `json:"latitude"`
	Longitude float64 `json:"longitude"`
	UpdatedAt string  `json:"updated_at"`
}

// HealthResponse структура для проверки здоровья
type HealthResponse struct {
	Status  string `json:"status"`
	Service string `json:"service"`
}
