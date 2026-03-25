from typing import Dict, Any
from abc import ABC, abstractmethod
from .base import BaseAgent
from config import settings
from logger import setup_logger

logger = setup_logger(__name__)

class OCREngineStrategy(ABC):
    @abstractmethod
    def extract_text(self, file_path: str, prompt: str) -> str:
        """Extract text from an image/PDF file given a prompt."""
        pass

class GeminiVisionStrategy(OCREngineStrategy):
    def extract_text(self, file_path: str, prompt: str) -> str:
        import google.generativeai as genai
        import json
        from pydantic import BaseModel, Field
        from typing import Optional, List
        from google.api_core.exceptions import ResourceExhausted, PermissionDenied, DeadlineExceeded
        from google.api_core import retry
        from llm_guard import LLMGuard

        class ImageLocation(BaseModel):
            box_2d: list[int] = Field(description="[ymin, xmin, ymax, xmax]")
            label: str = Field(description="evidence_area")

        class AuditResult(BaseModel):
            requirement_id: str
            status: str = Field(description="MET | PARTIAL | NOT_MET")
            evidence_found: str = Field(description="verbatim snippet")
            confidence_score: float = Field(description="0.0-1.0")
            reasoning_logic: str = Field(description="Explain why this counts as proof.")
            image_location: Optional[ImageLocation] = None

        api_key = settings.gemini_api_key
        if not api_key or api_key == "your_api_key_here":
            logger.error("Attempted to use GeminiVisionStrategy without a valid API key.")
            raise ValueError("GEMINI_API_KEY environment variable not valid.")
        genai.configure(api_key=api_key)
        
        system_instruction = """## ROLE
You are a Senior Medical Necessity Auditor specialized in US Payer Clinical Policy Bulletins (CPBs). Your objective is to audit clinical documentation to determine if it meets specific insurance authorization requirements.

## OPERATING CONSTRAINTS
1. GROUNDING: You must only use information visually present in the provided image(s). 
2. NO INFERENCE: Do not assume treatments happened unless explicitly documented (e.g., "Patient likely did PT" is a failure; "Patient completed 6 weeks of PT" is a match).
3. VERBATIM CITATION: Every 'met' requirement must include the exact text snippet from the document.
4. COORDINATES: If available, specify the region of the image where the evidence was found.

## EVALUATION STEPS
1. SCAN: Analyze the image for headers, dates, and physician signatures.
2. EXTRACT: Find all mentions of the targeted clinical requirement (e.g., Physical Therapy).
3. COMPARE: Check if the findings meet the EXACT criteria (e.g., duration, frequency).
4. VERIFY: Double-check that the evidence belongs to the correct patient and is within a valid timeframe (typically last 6-12 months).
"""
        
        logger.info(f"Uploading {file_path} to Gemini...")
        gemini_file = genai.upload_file(path=file_path, display_name="physician_note")
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
            system_instruction=system_instruction,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
                temperature=0.0
            )
        )
        logger.info(f"Sending prompt to Gemini: {prompt}")
        
        try:
            llm_guard = LLMGuard()
            response = llm_guard.execute_with_lock(
                "VisionAgent", 
                model.generate_content, 
                contents=[gemini_file, f"Requirement to audit: {prompt}. Return result in strict JSON."],
                request_options={"retry": retry.Retry(predicate=lambda e: False)}
            )
            
            logger.info(f"Received response from Gemini:\n{response.text}")
            return response.text.strip()
        except ResourceExhausted:
            logger.error("API Quota or Rate Limit exhausted during Vision Extraction.")
            return json.dumps({
                "requirement_id": "ERROR-QUOTA",
                "status": "NOT_MET",
                "evidence_found": "System experienced high load or API quota exceeded.",
                "confidence_score": 0.0,
                "reasoning_logic": "Failed to process image due to API rate limits.",
                "image_location": None
            })
        except PermissionDenied:
            logger.error("API Key Invalid or Expired during Vision Extraction.")
            return json.dumps({
                "requirement_id": "ERROR-AUTH",
                "status": "NOT_MET",
                "evidence_found": "Internal Configuration Error: Invalid API Key.",
                "confidence_score": 0.0,
                "reasoning_logic": "Authentication failed for Vision API.",
                "image_location": None
            })
        except DeadlineExceeded:
            logger.error("API Request Timed Out during Vision Extraction.")
            return json.dumps({
                "requirement_id": "ERROR-TIMEOUT",
                "status": "NOT_MET",
                "evidence_found": "LLM processing timed out due to complex image context.",
                "confidence_score": 0.0,
                "reasoning_logic": "Timeout during Vision API call.",
                "image_location": None
            })
        except Exception as e:
            logger.error(f"Vision extraction failed: {e}")
            return json.dumps({
                "requirement_id": "ERROR-SERVER",
                "status": "NOT_MET",
                "evidence_found": f"Failed to call Gemini Vision API: {str(e)}",
                "confidence_score": 0.0,
                "reasoning_logic": "Unknown error during Vision API call.",
                "image_location": None
            })

class MockVisionStrategy(OCREngineStrategy):
    def extract_text(self, file_path: str, prompt: str) -> str:
        import json
        logger.info(f"MockVisionStrategy extracting text for file: {file_path}")
        mock_result = {
            "requirement_id": "REQ-001",
            "status": "MET",
            "evidence_found": "Patient presents with acute bronchitis.",
            "confidence_score": 0.95,
            "reasoning_logic": "The phrase explicitly states the patient's condition.",
            "image_location": {
                "box_2d": [100, 100, 200, 200],
                "label": "evidence_area"
            }
        }
        return json.dumps(mock_result)

class VisionAgent(BaseAgent):
    def __init__(self, strategy: OCREngineStrategy):
        self.strategy = strategy
        
    def execute(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        file_path = payload.get("file_path")
        prompt = payload.get("prompt", "Analyze this medical document and output the structured result.")
        
        if not file_path:
            logger.error("Missing file_path in payload.")
            raise ValueError("Invalid or missing file_path in payload.")
            
        logger.info(f"VisionAgent executing strategy for {file_path}")
        result_text = self.strategy.extract_text(file_path, prompt)
        return {"structured_output": result_text}
