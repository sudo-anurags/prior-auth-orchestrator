import os
import json
import time
from main import OrchestrateRequest
from orchestrator import Orchestrator

# Create a mock text file for Vision fallback
mock_doc_path = "sample_physician_note.png"
if not os.path.exists(mock_doc_path):
    with open(mock_doc_path, "w") as f:
        f.write("Patient presents with acute symptoms requiring evaluation. See attached records.")

test_suite = [
    {
        "test_name": "Patient 1: Lumbar / Back Pain",
        "description": "Patient with chronic low back pain. Should query RAG for Spinal/Lumbar criteria.",
        "patient_id": "a49d2226-6a7c-9aaa-7ec9-8974f3855274",
        "condition": "Chronic low back pain (finding)"
    },
    {
        "test_name": "Patient 2: Cardiac / Heart Disease",
        "description": "Patient with cardiac issues. Should query RAG for Ischemic heart disease criteria.",
        "patient_id": "182b5fa5-9a66-b61f-0ca4-0106c17f92a8",
        "condition": "Ischemic heart disease (disorder)"
    },
    {
        "test_name": "Patient 3: Orthopedic / Sprain",
        "description": "Patient with orthopedic wrist sprain. Should query RAG for skeletal/joint criteria.",
        "patient_id": "d30ace70-ad74-f9a6-2433-a5f28a25a03d",
        "condition": "Sprain of wrist (disorder)"
    }
]

print(f"Executing Multi-Patient Test Suite...")
orchestrator = Orchestrator()

# Initialize output artifact
with open("output.txt", "w") as out_file:
    out_file.write("=======================================================\n")
    out_file.write("MULTI-PATIENT PRIOR AUTHORIZATION TEST SUITE RESULTS\n")
    out_file.write("=======================================================\n\n")

for i, test_case in enumerate(test_suite):
    print(f"\n=======================================================")
    print(f"Running Test {i+1}: {test_case['test_name']}")
    print(f"Goal: {test_case['description']}")
    print(f"=======================================================")
    
    req = OrchestrateRequest(
        request_id=f"REQ-TEST-MULTI-{i+1}",
        payer_id="PAYER_UHC",
        patient_id=test_case["patient_id"],
        doc_path=mock_doc_path,
        policy_path="/Users/anuragsrivastava/.gemini/antigravity/scratch/prior-auth-orchestrator/UHCPolicy.pdf"
    )

    try:
        t0 = time.time()
        result = orchestrator.process_request(
            request_id=req.request_id, 
            payer_id=req.payer_id, 
            patient_id=req.patient_id, 
            doc_path=req.doc_path, 
            policy_path=req.policy_path,
            requested_procedure=test_case["condition"]
        )
        t1 = time.time()
        
        scorecard = (
            f"\n--- SCORECARD FOR TEST {i+1} ---\n"
            f"Test Case: {test_case['test_name']}\n"
            f"Patient ID: {test_case['patient_id']}\n"
            f"Condition: {test_case['condition']}\n"
            f"Decision: {result.get('decision')}\n"
            f"Acceptance Level: {result.get('level_of_acceptance')}/10\n"
            f"Reasoning: {result.get('reasoning')}\n"
            f"Time Taken: {round(t1-t0, 2)} seconds\n"
            "--------------------------------\n\n"
        )
        print(scorecard)
        with open("output.txt", "a") as out_file:
            out_file.write(scorecard)
            
    except Exception as e:
        error_msg = f"Error during execution of test {i+1}: {e}\n"
        print(error_msg)
        with open("output.txt", "a") as out_file:
            out_file.write(error_msg)
        
    print("Waiting 5 seconds between tests to respect Gemini quotas...")
    time.sleep(5)

print("\nAll tests completed. Results saved to output.txt")
