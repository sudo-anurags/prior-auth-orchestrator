package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"sync"
	"time"
)

func main() {
	gatewayURL := "http://localhost:8080/submit-auth"
	numRequests := 10

	var wg sync.WaitGroup
	var mu sync.Mutex
	successCount := 0

	fmt.Printf("Starting 10x stability test for Mock Portal Browser Agent...\n")

	for i := 1; i <= numRequests; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			
			payload := map[string]string{
				"request_id": fmt.Sprintf("REQ-%d", id),
				"payer_id":   "PAYER_CLINICAL_PORTAL",
				"patient_id": fmt.Sprintf("PAT-%d", id),
				"doc_path":   "../test_data/sample_physician_note.png",
			}
			
			jsonData, _ := json.Marshal(payload)
			
			// Introduce slight staggered start to avoid massive parallel collisions
			time.Sleep(time.Duration(id) * 3 * time.Second)

			log.Printf("Request %d initiated", id)
			resp, err := http.Post(gatewayURL, "application/json", bytes.NewBuffer(jsonData))
			
			if err != nil {
				log.Printf("Request %d failed to connect: %v", id, err)
				return
			}
			defer resp.Body.Close()

			if resp.StatusCode == http.StatusOK {
				mu.Lock()
				successCount++
				mu.Unlock()
				log.Printf("Request %d Succeeded (Status 200)", id)
			} else {
				log.Printf("Request %d Failed (Status %d)", id, resp.StatusCode)
			}
		}(i)
	}

	wg.Wait()

	fmt.Printf("\n=======================\n")
	fmt.Printf("Stability Test Results:\n")
	fmt.Printf("Success Rate: %d/%d (%.2f%%)\n", successCount, numRequests, float64(successCount)/float64(numRequests)*100)
	fmt.Printf("=======================\n")
	
	if successCount == numRequests {
		fmt.Println("TEST PASSED: 10x stability achieved directly via Self-Healing.")
	} else {
		fmt.Println("TEST FAILED: Success count not reached.")
	}
}
