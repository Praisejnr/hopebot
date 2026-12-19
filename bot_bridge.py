import json

from pyodide.http import pyfetch
from workers import Response, WorkerEntrypoint

from ai import gemini_chatbot

from database import (
    user_exists,
    save_or_update_user,
    check_ai_quota,
    record_ai_usage,
    get_due_users,
    record_followup_sent,
    FOLLOWUP_INTERVALS,
    current_timestamp
)


# SETTINGS

AI_COOLDOWN_SECONDS = 5
AI_DAILY_CAP = 10


# TELEGRAM MESSAGE FUNCTION

async def send_telegram_message(token, chat_id, text):

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    response = await pyfetch(
        url,
        method="POST",
        headers={"Content-Type": "application/json"},
        body=json.dumps({
            "chat_id": chat_id,
            "text": text
        })
    )

    result = await response.json()

    if response.status != 200 or not result.get("ok"):
        print("Telegram Error:", result)
        return False

    return True


# MAIN WORKER

class Default(WorkerEntrypoint):

    # HANDLE TELEGRAM WEBHOOK

    async def fetch(self, request):

        if request.method == "GET":
            return Response("HopeBot is running!", status=200)

        if request.method != "POST":
            return Response("Method Not Allowed", status=405)

        token = getattr(self.env, "TELEGRAM_BOT_TOKEN", "")
        gemini_key = getattr(self.env, "GEMINI_API_KEY", "")

        db = self.env.DB

        if not token or not gemini_key:
            print("Missing API credentials")
            return Response("Server configuration error", status=500)

        try:
            data = json.loads(await request.text())

        except Exception:
            return Response("Invalid JSON", status=400)

        message = data.get("message") or data.get("edited_message")

        if not message:
            return Response("OK", status=200)

        user = message.get("from") or {}
        chat = message.get("chat") or {}

        user_id = user.get("id")
        chat_id = chat.get("id")
        message_text = message.get("text")

        if not user_id or not chat_id or not message_text:
            return Response("OK", status=200)

        user_id = str(user_id)
        name = user.get("first_name") or "there"

        now = current_timestamp()

        try:

            # CHECK WHETHER USER IS NEW

            is_new = not await user_exists(db, user_id)

            # REGISTER OR UPDATE USER
            # Every new interaction resets the follow-up sequence.

            await save_or_update_user(
                db,
                user_id,
                name,
                now
            )

            # WELCOME NEW USERS

            if is_new:

                await send_telegram_message(
                    token,
                    chat_id,
                    f"Hello, {name}, I got you saved to check up on you all the time."
                )

                return Response("OK", status=200)

            # CHECK AI USAGE LIMITS

            allowed, reason = await check_ai_quota(
                db,
                user_id,
                AI_COOLDOWN_SECONDS,
                AI_DAILY_CAP
            )

            if not allowed:

                if reason.startswith("cooldown:"):

                    wait_sec = reason.split(":", 1)[1]

                    await send_telegram_message(
                        token,
                        chat_id,
                        f"Please wait {wait_sec} seconds before asking another question."
                    )

                    return Response("OK", status=200)

                if reason == "daily_cap":

                    await send_telegram_message(
                        token,
                        chat_id,
                        f"Well, it's my time to pack. I am out of words. We can continue tommorow. Make sure you take care."
                    )

                    return Response("OK", status=200)

            # GENERATE AI RESPONSE

            try:

                reply = await gemini_chatbot(
                    message_text,
                    gemini_key
                )

            except Exception as error:

                print("Gemini Error:", str(error))

                await send_telegram_message(
                    token,
                    chat_id,
                    "Sorry, something went wrong. Please try again."
                )

                return Response("OK", status=200)

            # SEND AI RESPONSE

            sent = await send_telegram_message(
                token,
                chat_id,
                reply
            )

            # RECORD USAGE AFTER SUCCESSFUL DELIVERY

            if sent:

                await record_ai_usage(
                    db,
                    user_id
                )

        except Exception as error:

            print("Message Handler Error:", str(error))

            return Response("Internal Server Error", status=500)

        return Response("OK", status=200)


    # AUTOMATIC FOLLOW-UP SYSTEM

    async def scheduled(self, controller, env, ctx):

        token = getattr(self.env, "TELEGRAM_BOT_TOKEN", "")
        db = self.env.DB

        if not token:
            print("Telegram token missing")
            return

        now = current_timestamp()

        try:

            # GET USERS WHO ARE DUE FOR FOLLOW-UP

            due_users = await get_due_users(db, now)

            print(
                f"Found {len(due_users)} users due for follow-up."
            )

            # FOLLOW-UP MESSAGES

            messages = [
                "Hello {name}, how have you been? Just checking up on you.",

                "Hello {name}, it's been a little while. How are things going?",

                "Hello {name}, we haven't heard from you in a few days. We hope you're doing well.",

                "Hello {name}, just one final check-in. We're always happy to hear from you."
            ]

            # PROCESS EACH USER

            for user in due_users:

                user_id = user.get("user_id")
                name = user.get("name") or "there"

                count = user.get("followup_count") or 0

                if not user_id or count >= 4:
                    continue

                # SELECT THE APPROPRIATE MESSAGE

                message = messages[count].format(name=name)

                try:

                    sent = await send_telegram_message(
                        token,
                        int(user_id),
                        message
                    )

                    # UPDATE DATABASE ONLY AFTER SUCCESSFUL DELIVERY

                    if sent:

                        if count < 3:

                            next_timestamp = (
                                (user.get("last_checked") or now)
                                + FOLLOWUP_INTERVALS[count + 1]
                            )

                        else:

                            next_timestamp = None

                        await record_followup_sent(
                            db,
                            user_id,
                            count,
                            next_timestamp
                        )

                        print(
                            f"Follow-up {count + 1} sent to {user_id}"
                        )

                    else:

                        print(
                            f"Could not deliver follow-up to {user_id}"
                        )

                except Exception as error:

                    print(
                        f"Follow-up failed for {user_id}:",
                        str(error)
                    )

        except Exception as error:

            print("Scheduled Job Error:", str(error))