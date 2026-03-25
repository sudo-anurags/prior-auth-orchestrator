import google.generativeai as genai
from config import settings

genai.configure(api_key=settings.gemini_api_key)

print("Available embedding models:")
for m in genai.list_models():
    if 'embedContent' in m.supported_generation_methods:
        print(f"Name: {m.name}")
