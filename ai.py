import json
import os
from pathlib import Path
from dotenv import load_dotenv
from pyodide.http import pyfetch

load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

MODEL = "gemini-2.5-flash"


async def gemini_chatbot(message: str) -> str:
  api_key = os.getenv("GEMINI_API_KEY")
  if not api_key:
    print("Error: GEMINI_API_KEY is not set")
    return "Sorry, my AI service is not configured right now."

  url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={api_key}"
  body = {"contents": [{"parts": [{"text": message}]}]}

  res = await pyfetch(
      url,
      method="POST",
      headers={"Content-Type": "application/json"},
      body=json.dumps(body),
  )

  if res.status == 200:
    data = await res.json()
    answer = data["candidates"][0]["content"]["parts"][0]["text"]
    print(f"response: {answer}")
    return answer

  err_text = await res.text()
  print(f"Error ({res.status}): {err_text}")
  return "Sorry, I couldn't generate a reply right now. Please try again."
