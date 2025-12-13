package main

import (
	"context"
	"log"
	"time"

	"go.mongodb.org/mongo-driver/bson"
	"go.mongodb.org/mongo-driver/mongo"
	"go.mongodb.org/mongo-driver/mongo/options"
)

var MongoClient *mongo.Client

func InitMongoDB(mongoURI string) error {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	client, err := mongo.Connect(ctx, options.Client().ApplyURI(mongoURI))
	if err != nil {
		log.Fatalf("Failed to connect to MongoDB: %v", err)
		return err
	}

	// Проверить подключение
	err = client.Ping(ctx, nil)
	if err != nil {
		log.Fatalf("Failed to ping MongoDB: %v", err)
		return err
	}

	MongoClient = client
	log.Println("✓ Connected to MongoDB")

	// Ensure 2dsphere index on driver_locations.location
	go func() {
		ctx2, cancel2 := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel2()
		coll := MongoClient.Database("geo_db").Collection("driver_locations")
		idxModel := mongo.IndexModel{
			Keys:    bson.D{{Key: "location", Value: "2dsphere"}},
			Options: options.Index().SetBackground(true).SetName("location_2dsphere"),
		}
		if _, err := coll.Indexes().CreateOne(ctx2, idxModel); err != nil {
			log.Printf("Failed to create 2dsphere index: %v", err)
		} else {
			log.Println("Ensured 2dsphere index on driver_locations.location")
		}
	}()
	return nil
}

func GetMongoClient() *mongo.Client {
	return MongoClient
}

func CloseMongoDB() error {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	return MongoClient.Disconnect(ctx)
}
