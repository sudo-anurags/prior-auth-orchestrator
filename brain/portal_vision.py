import json
import google.generativeai as genai
from pydantic import BaseModel, Field
import base64
from config import settings
from logger import setup_logger

logger = setup_logger(__name__)

class ClickCoordinates(BaseModel):
    x: int = Field(description="The X coordinate to click on")
    y: int = Field(description="The Y coordinate to click on")
    reasoning: str = Field(description="Explanation of why this coordinate was chosen based on the visual layout")
    captcha_detected: bool = Field(description="Set to true if a CAPTCHA or blocking security challenge is visible")

class UIHealer:
    def __init__(self):
        self.api_key = settings.gemini_api_key
        if self.api_key and self.api_key != "your_api_key_here":
            genai.configure(api_key=self.api_key)
            logger.info("UIHealer initialized with Gemini API key.")
        else:
            logger.warning("UIHealer initialized without a valid API key. Using mock responses.")

    def identify_ui_element(self, image_data: bytes, goal: str) -> dict:
        """
        Uses Gemini 1.5 Pro to analyze a screenshot and return coordinates for a specific goal.
        """
        logger.info(f"Identifying UI element for goal: '{goal}'")
        if not self.api_key or self.api_key == "your_api_key_here":
            # Mock coordinate response for testing when API key is not present
            logger.info("Returning mocked coordinates.")
            return {
                "x": 100,
                "y": 100,
                "reasoning": "Mocking coordinate click because Gemini API key is missing.",
                "captcha_detected": False,
                "mocked": True
            }

        try:
            model = genai.GenerativeModel(
                model_name="gemini-1.5-pro",
                generation_config=genai.GenerationConfig(
                    response_mime_type="application/json",
                    response_schema=ClickCoordinates,
                    temperature=0.0
                )
            )

            prompt = f"""You are a Robotic Process Automation specialist. You are looking at a screenshot of a medical insurance portal.
Primary Goal: {goal}
Secondary Goal: Identify any 'Error' messages or 'Loading' spinners on the screen.
Instruction: Provide the coordinates for the click in a JSON format. If you see a CAPTCHA, explicitly flag it as 'CAPTCHA_DETECTED'."""
            
            # Use data URI/blob for direct bytes passing
            image_parts = [
                {
                    "mime_type": "image/png",
                    "data": base64.b64encode(image_data).decode("utf-8")
                }
            ]
            
            logger.info("Sending screenshot to Gemini 1.5 Pro.")
            response = model.generate_content([image_parts[0], prompt])
            result = json.loads(response.text)
            result["mocked"] = False
            logger.info(f"Gemini response received: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Error communicating with Gemini: {str(e)}")
            return {
                "error": str(e),
                "captcha_detected": False,
                "mocked": False
            }
