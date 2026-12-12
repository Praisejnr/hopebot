import json
import os
from pyodide.http import pyfetch
from workers import Response, WorkerEntrypoint

from ai import gemini_chatbot


def get_env_value(env, key: str) -> str:
  val = getattr(env, key, None) if env is not None else None
  if val:
    return str(val)
  return os.getenv(key) or " "


async def send_telegram_message(token: str, chat_id: int | str, text: str) -> None:
  url = f"https://api.telegram.org/bot{token}/sendMessage"
  await pyfetch(
      url,
      method="POST",
      headers={"Content-Type": "application/json"},
      body=json.dumps({"chat_id": chat_id, "text": text}),
  )


class Default(WorkerEntrypoint):

  async def fetch(self, request):
    if request.method != "POST":
      return Response("OK", status=200)

    token = get_env_value(self.env, "TELEGRAM_BOT_TOKEN")
    gemini_key = get_env_value(self.env, "GEMINI_API_KEY")
    if gemini_key:
      os.environ["GEMINI_API_KEY"] = gemini_key

    data = json.loads(await request.text())
    message = data.get("message") or data.get("edited_message")
    if not message:
      return Response("OK", status=200)

    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    text = message.get("text")
    if not chat_id or not text:
      return Response("OK", status=200)

    reply = await gemini_chatbot(text)
    if token:
      await send_telegram_message(token, chat_id, reply)

    return Response("OK", status=200)
