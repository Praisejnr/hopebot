import json
import os
from telegram import Update
from telegram.ext import Application, MessageHandler, filters
from workers import Response, WorkerEntrypoint

from ai import gemini_chatbot

AI_DAILY_CAP = 10
_ptb_app: Application | None = None


async def get_app(token: str) -> Application:
    global _ptb_app
    if _ptb_app is None:
        _ptb_app = Application.builder().token(token).build()
        _ptb_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        await _ptb_app.initialize()
    return _ptb_app


async def handle_message(update: Update, context):
    user = update.effective_user
    if not user or not update.message or not update.message.text:
        return

    reply = gemini_chatbot(update.message.text) or f"AI reply to: {update.message.text}"
    await update.message.reply_text(reply)


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        if request.method != "POST":
            return Response("OK", status=200)

        token = getattr(self.env, "TELEGRAM_BOT_TOKEN", None) or os.getenv("TELEGRAM_BOT_TOKEN") or ""
        payload = json.loads(await request.text())
        app = await get_app(token)
        update = Update.de_json(payload, app.bot)
        await app.process_update(update)
        return Response("OK", status=200)
