import json
from .base import BaseAgent
from typing import Dict, Any
from config import settings
from logger import setup_logger

logger = setup_logger(__name__)

class RefinerAgent(BaseAgent):
    def execute(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Takes the output of the VisionAuditor and the original image path.
        Acts as a 'Prosecutor' to prove the first agent was wrong.
        """
        file_path = payload.get("file_path")
        vision_output = payload.get("vision_output")
        
        if not file_path or not vision_output:
            logger.error("Missing file_path or vision_output for refinement.")
            raise ValueError("Missing file_path or vision_output for refinement.")
            
        api_key = settings.gemini_api_key
        
        if not api_key or api_key == "your_api_key_here":
            # Mock behavior if no valid API key is present
            logger.info("Using mock behavior in RefinerAgent due to missing API key.")
            return {
                "consensus_reached": True,
                "refiner_feedback": "Looks correct based on mock data.",
                "final_decision": "MET"
            }
            
        import google.generativeai as genai
        from pydantic import BaseModel, Field
        
        class RefinerResult(BaseModel):
            consensus_reached: bool = Field(description="True if VisionAgent output is factually correct based on the image.")
            refiner_feedback: str = Field(description="Explanation of why consensus was reached or denied.")
            final_decision: str = Field(description="MET | PARTIAL | NOT_MET")

        genai.configure(api_key=api_key)
        
        logger.info(f"Uploading or retrieving file {file_path} in RefinerAgent.")
        gemini_file = genai.get_file(name=payload.get("gemini_file_name")) if payload.get("gemini_file_name") else genai.upload_file(path=file_path)
        
        system_instruction = """## ROLE
You are a Refiner Agent acting as a 'Prosecutor'. Your job is to review the output of a VisionAuditor and critically try to prove if it is wrong (e.g. wrong dates, misattributed diagnosis).
Only if you independently verify the evidence from the image matches the auditor's claim should you indicate consensus_reached=True.
"""
        model = genai.GenerativeModel(
            model_name="gemini-1.5-pro",
            system_instruction=system_instruction,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
                response_schema=RefinerResult,
                temperature=0.0
            )
        )
        
        prompt = f"VisionAuditor output:\n{json.dumps(vision_output, indent=2)}\n\nReview the provided image and determine if this output is accurate."
        logger.info("Sending prompt to Gemini for refinement.")
        response = model.generate_content([gemini_file, prompt])
        logger.info("Received response from Gemini.")
        
        try:
            return json.loads(response.text)
        except:
            logger.error("Failed to parse JSON response from Gemini.")
            return {
                "consensus_reached": False,
                "refiner_feedback": "Failed to parse JSON response from Gemini.",
                "final_decision": "NOT_MET"
            }
