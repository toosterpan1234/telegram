import os
import json
import threading
import requests
import asyncio
from flask import Flask
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ────────────────────────────
# 🌐 Flask keep-alive
# ────────────────────────────
app = Flask(__name__)

@app.route("/")
def home():
    return "Bot is running"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

# ────────────────────────────
# 🔐 CONFIG
# ────────────────────────────
OPENROUTER_API_KEY = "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"
TELEGRAM_BOT_TOKEN = "8594439271:AAE8zTwFAfQCQZIjRe3E-QlqKeuMoS189yY"
MODEL_ID = "meta-llama/llama-3.3-70b-instruct:free"

SYSTEM_PROMPT = """
You are a calm, emotionally intelligent narrator.

Generate a 30-second Instagram Reel script:
Hook → Story → Shift → Close → Quote.

Rules:
- Refine raw drafts automatically
- Second-person voice
- Calm, grounded tone
- No headings
- No explanations
- Output ONLY the script
"""

# ────────────────────────────
# 🤖 OpenRouter
# ────────────────────────────
def call_openrouter(messages):
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        data=json.dumps({
            "model": MODEL_ID,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 350,
        }),
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]

async def get_llm_response(messages):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, call_openrouter, messages)

# ────────────────────────────
# 🧠 Helpers
# ────────────────────────────
def looks_like_draft(text: str) -> bool:
    return len(text.splitlines()) >= 4 or len(text.split()) > 80

# ────────────────────────────
# 📩 Handlers
# ────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["history"] = [{"role": "system", "content": SYSTEM_PROMPT}]
    await update.message.reply_text("Send anything. I’ll turn it into a reel script.")

async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("🔄 New conversation started.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    await update.message.reply_text("✅ Message received")

    if "history" not in context.user_data:
        context.user_data["history"] = [{"role": "system", "content": SYSTEM_PROMPT}]

    if looks_like_draft(user_text):
        user_text = f"Refine this draft into a 30-second reel script:\n{user_text}"

    context.user_data["history"].append({"role": "user", "content": user_text})

    await context.bot.send_chat_action(
        chat_id=update.message.chat_id,
        action=ChatAction.TYPING
    )

    try:
        reply = await get_llm_response(context.user_data["history"])
        context.user_data["history"].append({"role": "assistant", "content": reply})
        await update.message.reply_text(reply)
    except Exception as e:
        await update.message.reply_text(f"❌ ERROR:\n{str(e)}")
        raise

# ────────────────────────────
# 🚀 RUN
# ────────────────────────────
if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()

    application = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("new", reset))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("✅ Bot live")
    application.run_polling(drop_pending_updates=True)
