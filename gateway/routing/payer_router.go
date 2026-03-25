package routing

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"log/slog"
	"os"
	"prior-auth-gateway/audit"
	"prior-auth-gateway/browser_agent"
	"prior-auth-gateway/config"
	"strings"
	"time"
)

type RoutingService struct {
	navigator *browser_agent.Navigator
	config    *config.Config
	auditSvc  *audit.AuditService
}

func NewRoutingService(cfg *config.Config, auditSvc *audit.AuditService) *RoutingService {
	return &RoutingService{
		config:   cfg,
		auditSvc: auditSvc,
	}
}

func (s *RoutingService) callOrchestrator(reqID, payerID, patientID, docPath, policyPath string) (map[string]interface{}, error) {
	if s.auditSvc != nil {
		s.auditSvc.LogEvent(reqID, patientID, payerID, "Orchestrator", "Started", "PENDING", nil, "PENDING", 0)
	}

	brainURL := fmt.Sprintf("%s/orchestrate-review", s.config.BrainServiceURL)

	payload := map[string]string{
		"request_id": reqID,
		"payer_id":   payerID,
		"patient_id": patientID,
		"doc_path":   docPath,
		"policy_path": policyPath,
	}
	jsonData, _ := json.Marshal(payload)

	req, err := http.NewRequest("POST", brainURL, bytes.NewBuffer(jsonData))
	if err != nil {
		return nil, err
	}
	req.Header.Add("Content-Type", "application/json")

	client := &http.Client{Timeout: 60 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		return nil, fmt.Errorf("orchestrator returned status %d: %s", resp.StatusCode, string(body))
	}

	var result map[string]interface{}
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return nil, err
	}

	return result, nil
}

func (s *RoutingService) SubmitRequest(reqID, payerID, patientID, docPath, policyPath string) (string, error) {
	slog.Info("Evaluating Routing for Payer", "payer_id", payerID)

	// Phase 5: Call Python Orchestrator purely to evaluate policy/evidence
	orchestratorResult, err := s.callOrchestrator(reqID, payerID, patientID, docPath, policyPath)
	if err != nil {
		slog.Error("Orchestrator evaluation failed", "error", err)
		if s.auditSvc != nil {
			s.auditSvc.LogEvent(reqID, patientID, payerID, "Orchestrator", "Failed", "FAILED", map[string]interface{}{"error": err.Error()}, "ERROR", 0)
		}
		return "", fmt.Errorf("orchestrator evaluation failed: %v", err)
	}

	decision, _ := orchestratorResult["decision"].(string)
	
	if s.auditSvc != nil {
		s.auditSvc.LogEvent(reqID, patientID, payerID, "Orchestrator", "Evaluated", "SUCCESS", orchestratorResult, decision, 1.0)
	}

	if decision == "DENIED" {
		slog.Warn("Orchestrator denied the request. Halting submission.")
		return "DENIED_BY_ORCHESTRATOR", nil
	}

	// Mocking logic: Real API (FHIR) vs Legacy Portal
	supportsFHIR := (payerID == "PAYER_UHC" || payerID == "PAYER_AETNA")

	if supportsFHIR {
		slog.Info("Payer supports FHIR R4. Submitting via API...", "payer_id", payerID)
		// Simulate API call
		if s.auditSvc != nil {
			s.auditSvc.LogEvent(reqID, patientID, payerID, "FHIR_Submitter", "Submit", "SUCCESS", nil, "SUBMITTED", 1.0)
		}
		return "API-REF-999999", nil
	}

	slog.Info("Payer requires web portal. Initializing Browser Agent fallback...", "payer_id", payerID)
	
	// Fallback to Browser Agent
	nav, err := browser_agent.NewNavigator(s.config)
	if err != nil {
		slog.Error("Failed to init browser agent", "error", err)
		return "", fmt.Errorf("failed to init browser agent: %v", err)
	}
	defer nav.Close()
	
	s.navigator = nav

	mockPortalURL := s.config.MockPortalURL
	
	// Ensure file:// URLs are properly resolved if they use relative paths like ../test
	if strings.HasPrefix(mockPortalURL, "file://../") {
		cwd, _ := os.Getwd()
		mockPortalURL = fmt.Sprintf("file://%s/%s", cwd, strings.TrimPrefix(mockPortalURL, "file://"))
	}

	slog.Info("Using Mock Portal URL", "url", mockPortalURL)
	ref, err := s.navigator.SubmitPriorAuth(mockPortalURL, patientID, docPath)
	if err != nil {
		slog.Error("Browser submission failed", "error", err)
		if s.auditSvc != nil {
			s.auditSvc.LogEvent(reqID, patientID, payerID, "BrowserAgent", "Submit", "FAILED", map[string]interface{}{"error": err.Error()}, "ERROR", 0)
		}
		return "", fmt.Errorf("browser submission failed: %v", err)
	}

	if s.auditSvc != nil {
		s.auditSvc.LogEvent(reqID, patientID, payerID, "BrowserAgent", "Submit", "SUCCESS", nil, "SUBMITTED", 1.0)
	}

	return ref, nil
}
