import logging
import google.generativeai as genai
from config import settings

# Enable debug logging for google api core
logging.basicConfig(level=logging.DEBUG)
logging.getLogger("google.api_core").setLevel(logging.DEBUG)
logging.getLogger("urllib3").setLevel(logging.DEBUG)

if settings.gemini_api_key and settings.gemini_api_key != "your_api_key_here":
    genai.configure(api_key=settings.gemini_api_key)
else:
    print("No valid key")
    exit(1)

model = genai.GenerativeModel('gemini-2.5-pro')

print("Starting bare-minimum test call...")
try:
    response = model.generate_content("Say hello.")
    print("Response payload:")
    print(response.text)
except Exception as e:
    print(f"Exception caught: {type(e).__name__} - {e}")
