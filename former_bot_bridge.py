import time
import os
from pathlib import Path
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes,MessageHandler, filters
from telegram.request import HTTPXRequest

from database import save_or_update_user, init_db, get_due_users, check_ai_quota, record_ai_usage
from ai import gemini_chatbot

load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")


CHECK_INTERVAL_SECONDS = 60
FOLLOWUP_SECONDS = 30
AI_COOLDOWN_SECONDS = 30
AI_DAILY_CAP = 10

async def generate_ai_reply(prompt_text: str):
    reply = gemini_chatbot(prompt_text)
    return reply or f"AI reply to: {prompt_text}"


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or not update.message:
        return
        
    uid = str(user.id)
    now = int(time.time())
    
    is_new = save_or_update_user(str(user.id), user.first_name, now)
    if is_new:
        await update.message.reply_text(f"Hello, {user.first_name}, I got you saved to check up on you all the time. ")
        return
        
    allowed, reason = check_ai_quota(uid, AI_COOLDOWN_SECONDS, AI_DAILY_CAP)
    if not allowed:
        if reason.startswith("cooldown:"):
            wait_sec = reason.split(":", 1)[1]
        elif reason == "daily_cap":
            await update.message.reply_text(f"You've hit today's limit of {AI_DAILY_CAP} AI replies. Try again tomorrow.")
            return
    reply_text = await generate_ai_reply(update.message.text)
    record_ai_usage(uid)
    await update.message.reply_text(reply_text)
    
    
async def checkup_job(context: ContextTypes.DEFAULT_TYPE):
    now = int(time.time())
    cutoff = now - FOLLOWUP_SECONDS
    due_users = get_due_users(cutoff)
    
    for user_id, name, _ in due_users:
        greeting_name = name or "there"
        await context.bot.send_message(chat_id=int(user_id), text=f"Hello {greeting_name},  How have you been. just checking up on you.")
        save_or_update_user(user_id, name, int(time.time()))
    
    
def main():
    init_db()
    request = HTTPXRequest(
    connect_timeout=20.0,
    read_timeout=20.0,
    write_timeout=20.0,
    pool_timeout=20.0,
)
    app = (
    ApplicationBuilder()
    .token(TOKEN)
    .request(request)
    .get_updates_request(request)
    .build()
)
    app.add_handler(MessageHandler(filters.TEXT, handle_message))
    app.job_queue.run_repeating(checkup_job, interval=CHECK_INTERVAL_SECONDS, first=10)
    
    print("Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()