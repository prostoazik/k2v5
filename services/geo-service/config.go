package main

import (
	"os"
)

type Config struct {
	MongoURI string
	MongoDBName string
	Port string
}

func LoadConfig() *Config {
	return &Config{
		MongoURI:    getEnv("MONGO_URI", "mongodb://admin:admin@localhost:27017"),
		MongoDBName: getEnv("MONGO_DB_NAME", "geo_db"),
		Port:        getEnv("PORT", "8001"),
	}
}

func getEnv(key, defaultVal string) string {
	if value, exists := os.LookupEnv(key); exists {
		return value
	}
	return defaultVal
}
