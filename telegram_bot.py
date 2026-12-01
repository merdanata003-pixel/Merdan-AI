
import os
import asyncio
import threading

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from google import genai

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

client = genai.Client(api_key=API_KEY) if API_KEY else None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Salam! Men Merdan AI 🤖\nMaňa soragyňy ýaz!"
    )


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not client:
        await update.message.reply_text("GEMINI_API_KEY tapylmady!")
        return

    question = update.message.text
    await update.message.chat.send_action("typing")

    try:
        response = await asyncio.to_thread(
            client.models.generate_content,
            model=MODEL,
            contents=question
        )

        answer = response.text or "Jogap taýýarlap bilmedim."

        for i in range(0, len(answer), 4000):
            await update.message.reply_text(answer[i:i + 4000])

    except Exception as e:
        print("GEMINI ERROR:", repr(e))
        await update.message.reply_text(
            "AI ýalňyşlygy: " + str(e)[:500]
        )


async def run_bot():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
    )

    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    await asyncio.Event().wait()


_bot_thread = None


def start_bot():
    global _bot_thread

    if not TOKEN:
        print("TELEGRAM_BOT_TOKEN tapylmady!")
        return

    if _bot_thread and _bot_thread.is_alive():
        return

    def runner():
        asyncio.run(run_bot())

    _bot_thread = threading.Thread(
        target=runner,
        daemon=True
    )
    _bot_thread.start()
