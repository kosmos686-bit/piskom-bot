import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    CallbackQueryHandler,
    filters,
)
import openai
import os

# ЛОГИ
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

# API ключи
BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

openai.api_key = OPENAI_API_KEY


# ---------- КНОПКИ ----------
def main_menu_keyboard():
    keyboard = [
        [InlineKeyboardButton("Контакты", callback_data="contacts")],
        [InlineKeyboardButton("Частые вопросы", callback_data="faq")],
        [InlineKeyboardButton("Связаться с менеджером", callback_data="manager")],
    ]
    return InlineKeyboardMarkup(keyboard)


# ---------- КОМАНДА /start ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я PisKom Assistant. Чем могу помочь?", reply_markup=main_menu_keyboard()
    )


# ---------- КЛИК ПО КНОПКАМ ----------
async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "contacts":
        await query.edit_message_text(
            "📞 Контакты:\n"
            "Владислав: 8 (985) 978-80-88\n"
            "Константин: 8 (963) 619-13-15\n"
            "Основной номер: 8 (985) 690-52-52"
        )

    elif query.data == "faq":
        await query.edit_message_text("❓ Частые вопросы:\nНапишите ваш вопрос текстом.")

    elif query.data == "manager":
        await query.edit_message_text(
            "Оставьте ваш номер телефона — менеджер свяжется с вами."
        )


# ---------- ОБЩЕНИЕ С ИИ ----------
async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text

    try:
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Ты вежливый помощник компании PisKom."},
                {"role": "user", "content": user_message},
            ],
        )

        ai_answer = response["choices"][0]["message"]["content"]
    except Exception:
        ai_answer = "Кажется, ИИ чуть задумался. Давайте попробуем позже 🙂"

    await update.message.reply_text(ai_answer)


# ---------- ЗАПУСК БОТА ----------
def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(menu_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))

    app.run_polling()


if __name__ == "__main__":
    main()
