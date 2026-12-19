import json
from pyodide.http import pyfetch


MODEL = "gemini-2.5-flash"


async def gemini_chatbot(message: str, api_key: str) -> str:

    if not api_key:
        return "Sorry, my AI service is not configured."

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/"
        f"models/{MODEL}:generateContent?key={api_key}"
    )

    body = {
        "contents": [
            {
                "parts": [
                    {"text": message}
                ]
            }
        ]
    }

    response = await pyfetch(
        url,
        method="POST",
        headers={
            "Content-Type": "application/json"
        },
        body=json.dumps(body)
    )

    if response.status != 200:

        error = await response.text()

        print("Gemini API Error:", response.status, error)

        return "Sorry, I couldn't generate a reply right now."

    data = await response.json()

    try:
        answer = data["candidates"][0]["content"]["parts"][0]["text"]

        print("Gemini Response:", answer)

        return answer

    except (KeyError, IndexError, TypeError):

        print("Unexpected Gemini response:", data)

        return "Sorry, I couldn't generate a response."