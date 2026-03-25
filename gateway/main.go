package main

import (
	"fmt"
	"log/slog"
	"net/http"
	"prior-auth-gateway/config"
	"prior-auth-gateway/logger"
	"prior-auth-gateway/routing"
	"prior-auth-gateway/models"
	"prior-auth-gateway/audit"

	"github.com/gin-gonic/gin"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"
)

var db *gorm.DB
var appConfig *config.Config
var auditLogService *audit.AuditService

func main() {
	// Initialize Config
	appConfig = config.LoadConfig()

	// Initialize Logger
	logger.SetupLogger(appConfig.LogLevel)
	slog.Info("Starting Gateway Application", "LogLevel", appConfig.LogLevel)

	// Initialize Gin router
	r := gin.Default()

	// Database Connection boilerplate using Config
	dsn := fmt.Sprintf("host=%s user=%s password=%s dbname=%s port=%s sslmode=disable TimeZone=UTC",
		appConfig.DBHost, appConfig.DBUser, appConfig.DBPass, appConfig.DBName, appConfig.DBPort)
	
	var err error
	db, err = gorm.Open(postgres.Open(dsn), &gorm.Config{})
	if err != nil {
		slog.Error("Failed to connect to database", "error", err)
	} else {
		slog.Info("Database connection initialized.")
		// Auto Migrate
		db.AutoMigrate(&models.AuditLog{})
		auditLogService = audit.NewAuditService(db)
	}

	// Health check endpoint
	r.GET("/health", func(c *gin.Context) {
		status := "ok"
		if db == nil {
			status = "db_disconnected"
			slog.Warn("Health check invoked with DB disconnected")
		}
		c.JSON(http.StatusOK, gin.H{
			"status": status,
		})
	})

	// Add Submit Auth Route
		
		if auditLogService != nil {
			auditLogService.LogEvent(req.RequestID, req.PatientID, req.PayerID, "Gateway", "Received", "SUCCESS", map[string]interface{}{"doc_path": req.DocPath, "policy_path": req.PolicyPath}, "PENDING", 1.0)
		}

		routerService := routing.NewRoutingService(appConfig, auditLogService)
		ref, err := routerService.SubmitRequest(req.RequestID, req.PayerID, req.PatientID, req.DocPath, req.PolicyPath)
		if err != nil {
			if auditLogService != nil {
				auditLogService.LogEvent(req.RequestID, req.PatientID, req.PayerID, "Gateway", "Routing", "FAILED", map[string]interface{}{"error": err.Error()}, "ERROR", 0.0)
			}
			slog.Error("Failed to submit request", "payer_id", req.PayerID, "error", err)
			c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
			return
		}

		if auditLogService != nil {
			auditLogService.LogEvent(req.RequestID, req.PatientID, req.PayerID, "Gateway", "Completed", "SUCCESS", map[string]interface{}{"reference": ref}, "SUCCESS", 1.0)
		}

		slog.Info("Successfully submitted Auth Request", "payer_id", req.PayerID, "reference_number", ref)
		c.JSON(http.StatusOK, gin.H{
			"status":           "success",
			"reference_number": ref,
			"payer_id":         req.PayerID,
		})
	})

	// Run the server
	slog.Info("Starting Gateway API on :8080")
	r.Run(":8080")
}
