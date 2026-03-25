package audit

import (
	"encoding/json"
	"log/slog"
	"prior-auth-gateway/models"

	"gorm.io/gorm"
)

type AuditService struct {
	db *gorm.DB
}

func NewAuditService(db *gorm.DB) *AuditService {
	return &AuditService{db: db}
}

// LogEvent creates a new audit trail entry
func (s *AuditService) LogEvent(requestID, patientID, payerID, agentName, action, status string, detailsMap map[string]interface{}, decision string, confidence float64) error {
	detailsJSON, err := json.Marshal(detailsMap)
	if err != nil {
		slog.Error("Failed to marshal audit details", "error", err, "request_id", requestID)
		detailsJSON = []byte("{}")
	}

	entry := models.AuditLog{
		RequestID:  requestID,
		PatientID:  patientID,
		PayerID:    payerID,
		AgentName:  agentName,
		Action:     action,
		Status:     status,
		Details:    string(detailsJSON),
		Decision:   decision,
		Confidence: confidence,
	}

	if err := s.db.Create(&entry).Error; err != nil {
		slog.Error("Failed to write audit log to database", "error", err, "request_id", requestID)
		return err
	}

	slog.Info("Audit Log Recorded", "request_id", requestID, "agent", agentName, "action", action, "status", status)
	return nil
}

// GetLogsByRequest retrieves the full trail for a given request ID
func (s *AuditService) GetLogsByRequest(requestID string) ([]models.AuditLog, error) {
	var logs []models.AuditLog
	if err := s.db.Where("request_id = ?", requestID).Order("created_at asc").Find(&logs).Error; err != nil {
		return nil, err
	}
	return logs, nil
}
