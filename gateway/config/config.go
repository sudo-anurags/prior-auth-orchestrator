package config

import (
	"log"
	"os"

	"github.com/joho/godotenv"
)

type Config struct {
	DBHost          string
	DBPort          string
	DBUser          string
	DBPass          string
	DBName          string
	BrainServiceURL string
	MockPortalURL   string
	LogLevel        string
}

func LoadConfig() *Config {
	err := godotenv.Load()
	if err != nil {
		log.Println("No .env file found or error reading it, using environment variables")
	}

	return &Config{
		DBHost:          getEnv("DB_HOST", "localhost"),
		DBPort:          getEnv("DB_PORT", "5432"),
		DBUser:          getEnv("DB_USER", "devuser"),
		DBPass:          getEnv("DB_PASSWORD", "devpassword"),
		DBName:          getEnv("DB_NAME", "healthtech_mvp"),
		BrainServiceURL: getEnv("BRAIN_SERVICE_URL", "http://localhost:8000"),
		MockPortalURL:   getEnv("MOCK_PORTAL_URL", "file://../test/mock_portal/index.html"),
		LogLevel:        getEnv("LOG_LEVEL", "info"),
	}
}

func getEnv(key string, defaultVal string) string {
	if value, exists := os.LookupEnv(key); exists {
		return value
	}
	return defaultVal
}
