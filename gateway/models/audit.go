package models

import (
	"time"

	"gorm.io/gorm"
)

// AuditLog represents a HIPAA-traceable event in the agentic workflow
type AuditLog struct {
	ID        uint           `gorm:"primarykey" json:"id"`
	CreatedAt time.Time      `json:"created_at"`
	UpdatedAt time.Time      `json:"updated_at"`
	DeletedAt gorm.DeletedAt `gorm:"index" json:"-"`

	RequestID    string `gorm:"index;size:255;not null" json:"request_id"`
	PatientID    string `gorm:"index;size:255" json:"patient_id"` // Note: In a real system, this would be pseudonymized
	PayerID      string `gorm:"size:255" json:"payer_id"`
	AgentName    string `gorm:"index;size:255;not null" json:"agent_name"` // e.g., "Gateway", "VisionAgent", "PolicyAgent", "Orchestrator"
	Action       string `gorm:"size:255;not null" json:"action"`           // e.g., "Received", "Extracted", "Matched", "Submitted"
	Status       string `gorm:"size:50;not null" json:"status"`            // "SUCCESS", "FAILED", "PENDING"
	Details      string `gorm:"type:text" json:"details"`                  // JSON string of inputs/outputs for debugging
	Decision     string `gorm:"size:255" json:"decision"`                  // e.g., "APPROVED", "DENIED", "MANUAL_REVIEW"
	Confidence   float64 `json:"confidence"`                                // AI confidence score where applicable
}
