from fastapi import FastAPI, File, UploadFile, Form, HTTPException
import uvicorn
from contextlib import asynccontextmanager
import tempfile
import os
import json

from portal_vision import UIHealer
from agents.vision import VisionAgent, GeminiVisionStrategy, MockVisionStrategy
from agents.refiner import RefinerAgent
from orchestrator import Orchestrator
from config import settings
from logger import logger
from pydantic import BaseModel

app = FastAPI(title="Brain API - AI Processing")

@app.get("/health")
def health_check():
    logger.info("Health check endpoint called.")
    return {"status": "ok"}

@app.post("/process-image")
async def process_image(file: UploadFile = File(...)):
    logger.info(f"Received /process-image request for file: {file.filename}")
    if not file.content_type.startswith("image/"):
        logger.error("Invalid file type uploaded. Must be an image.")
        raise HTTPException(400, "Must be an image format.")
    
    content = await file.read()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as temp_file:
        temp_file.write(content)
        temp_path = temp_file.name
        
    try:
        api_key = settings.gemini_api_key
        if not api_key or api_key == "your_api_key_here":
            logger.info("Using MockVisionStrategy")
            strategy = MockVisionStrategy()
        else:
            logger.info("Using GeminiVisionStrategy")
            strategy = GeminiVisionStrategy()
            
        vision_agent = VisionAgent(strategy=strategy)
        prompt = "Analyze this physician note and extract the 'Diagnosis' or 'Assessment' field. Return only the diagnosis as text. If none is found, return 'No diagnosis found'."
        
        logger.info(f"Executing vision agent on {temp_path}")
        result_str = vision_agent.execute({"file_path": temp_path, "prompt": prompt})["structured_output"]
        
        # Try to parse JSON output to keep it clean, else return raw text
        try:
            result = json.loads(result_str)
        except json.JSONDecodeError:
            result = {"raw_text": result_str}
            
        logger.info("Successfully processed image.")
        return {"diagnosis": result, "filename": file.filename, "status": "success"}
    except Exception as e:
        logger.error(f"Error processing image: {str(e)}")
        raise HTTPException(500, f"Error processing image: {str(e)}")
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

@app.post("/audit-document")
async def audit_document(requirement: str = Form(...), file: UploadFile = File(...)):
    logger.info(f"Received /audit-document for file: {file.filename} with requirement: {requirement}")
    if not file.content_type.startswith("image/"):
        logger.error("Invalid file type uploaded. Must be an image.")
        raise HTTPException(400, "Must be an image format.")
    
    content = await file.read()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as temp_file:
        temp_file.write(content)
        temp_path = temp_file.name
        
    try:
        api_key = settings.gemini_api_key
        if not api_key or api_key == "your_api_key_here":
            logger.info("Using MockVisionStrategy")
            strategy = MockVisionStrategy()
        else:
            logger.info("Using GeminiVisionStrategy")
            strategy = GeminiVisionStrategy()
            
        # 1. VisionAgent
        vision_agent = VisionAgent(strategy=strategy)
        logger.info(f"Executing vision agent on {temp_path}")
        vision_resp = vision_agent.execute({"file_path": temp_path, "prompt": requirement})
        vision_output_str = vision_resp["structured_output"]
        
        try:
            vision_output = json.loads(vision_output_str)
        except json.JSONDecodeError:
            vision_output = {"raw_text": vision_output_str}
            
        # 2. RefinerAgent
        refiner_agent = RefinerAgent()
        logger.info("Executing RefinerAgent")
        refiner_output = refiner_agent.execute({
            "file_path": temp_path,
            "vision_output": vision_output
        })
        
        logger.info("Successfully audited document.")
        return {
            "requirement": requirement,
            "vision_auditor_output": vision_output,
            "refiner_output": refiner_output,
            "filename": file.filename,
            "auto_verified": refiner_output.get("consensus_reached", False)
        }
    except Exception as e:
        logger.error(f"Error auditing document: {str(e)}")
        raise HTTPException(500, f"Error auditing document: {str(e)}")
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

@app.post("/heal-ui")
async def heal_ui(goal: str = Form(...), file: UploadFile = File(...)):
    """
    Called by Playwright-Go agent when standard UI interaction fails.
    """
    logger.info(f"Received heal-ui request for goal: {goal}")
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_path = temp_file.name
        
        healer = UIHealer()
        result = healer.get_coordinates(temp_path, goal)
        os.remove(temp_path)
        
        return result
    except Exception as e:
        logger.error(f"Error in heal-ui endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class OrchestrateRequest(BaseModel):
    request_id: str
    payer_id: str
    patient_id: str
    doc_path: str
    policy_path: str

@app.post("/orchestrate-review")
async def orchestrate_review(req: OrchestrateRequest):
    """
    Central Orchestrator endpoint.
    Called by Go Gateway API to perform Phase 5 agentic review:
    Vision (Ingest) -> Policy (RAG) -> Evidence (NLP) -> Decision
    """
    logger.info(f"Received orchestration request: {req.request_id} for Payer: {req.payer_id}")
    try:
        orchestrator = Orchestrator()
        # For the MVP, we assume the file exists on a shared disk space accessible by both microservices
        if not os.path.exists(req.doc_path):
            logger.warning(f"File not found at: {req.doc_path}. Adjusting path for MVP execution context.")
            adjusted_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), req.doc_path.lstrip("../"))
            if not os.path.exists(adjusted_path):
                raise FileNotFoundError(f"Document path unresolvable: {req.doc_path} and {adjusted_path}")
            req.doc_path = adjusted_path

        if not os.path.exists(req.policy_path):
            logger.warning(f"Policy PDF not found at: {req.policy_path}. Adjusting path for MVP execution context.")
            adjusted_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), req.policy_path.lstrip("../"))
            if not os.path.exists(adjusted_path):
                raise FileNotFoundError(f"Policy path unresolvable: {req.policy_path} and {adjusted_path}")
            req.policy_path = adjusted_path

        result = orchestrator.process_request(req.request_id, req.payer_id, req.patient_id, req.doc_path, req.policy_path)
        return result
    except Exception as e:
        logger.error(f"Error in /orchestrate-review endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    logger.info(f"Starting Brain API on {settings.host}:{settings.port}")
    uvicorn.run("main:app", host=settings.host, port=settings.port, reload=True, log_level=settings.log_level.lower())
