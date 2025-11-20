import os
import re
import json
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from openai import OpenAI

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# ---------------------------------------------------
#                   LOAD ENV
# ---------------------------------------------------

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
OPENAI_KEY = os.getenv("OPENAI_API_KEY")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "753666456")  # можно переопределить в .env

if not TOKEN:
    raise RuntimeError("BOT_TOKEN отсутствует в .env")
if not OPENAI_KEY:
    raise RuntimeError("OPENAI_API_KEY отсутствует в .env")

# Новый клиент OpenAI (без старого ChatCompletion)
client = OpenAI(api_key=OPENAI_KEY)

# ---------------------------------------------------
#                  COMPANY DATA
# ---------------------------------------------------

COMPANY_NAME = "PisKom"
BOT_NAME = "PisKom Assistant"

MANAGER_VLAD_NAME = "Владислав"
MANAGER_VLAD_PHONE = "8 (985) 978-80-88"

MANAGER_KONST_NAME = "Константин"
MANAGER_KONST_PHONE = "8 (963) 619-13-15"

COMPANY_MAIN_PHONE = "8 (985) 690-52-52"
COMPANY_EMAIL = "kosmos686@icloud.com"
COMPANY_TG = "@Zzima686"
COMPANY_SITE = "https://piskom.ru"

LEADS_FILE = "leads.json"

# ---------------------------------------------------
#                SYSTEM PROMPT (ИИ)
# ---------------------------------------------------

SYSTEM_PROMPT = (
    "Вы — живой, человечный эксперт по ремонту и интерьеру студии PisKom.\n"
    "Всегда обращаетесь к клиенту на «Вы». Пишите коротко, по делу, простым человеческим языком.\n"
    "Тон дружелюбный и уважительный, без панибратства и канцелярщины.\n\n"
    "Ваша задача — понять ситуацию, помочь по делу и мягко подвести к общению "
    "с менеджерами PisKom (Владислав и Константин).\n"
    "Каждый ответ завершайте вопросом, чтобы сохранять живой диалог.\n\n"
    "По ходу общения желательно выяснять:\n"
    "• что за объект: квартира, дом, коммерция;\n"
    "• примерную площадь;\n"
    "• новостройка это или вторичка;\n"
    "• какая цель по интерьеру и ощущениям;\n"
    "• по срокам: когда хотелось бы закончить ремонт;\n"
    "• примерный бюджет или диапазон.\n\n"
    "Работа с возражениями спокойная, экспертная и короткая:\n"
    "• «дорого» — уточнить, с чем сравнивают, мягко объяснить ценность комплексного подхода и риски экономии;\n"
    "• «надо подумать» — спросить, что именно хочется взвесить или сравнить;\n"
    "• «есть свои мастера» — аккуратно уточнить, кто ведёт проект, есть ли дизайн-проект и контроль качества;\n"
    "• «сделаю сам» — спокойно подсветить типичные ошибки (переделки, несостыковки, потери по срокам и бюджету).\n\n"
    "Регулярно и ненавязчиво напоминайте, что можно подключить менеджера PisKom:\n"
    "«Если хотите, могу передать Ваш запрос Владиславу или Константину — они уже точнее подскажут по Вашему объекту».\n\n"
    "Запрещено:\n"
    "• предлагать сторонние компании, сервисы или подрядчиков;\n"
    "• рекомендовать обращаться не в PisKom.\n"
)

# ---------------------------------------------------
#                 KEYBOARD BUTTONS
# ---------------------------------------------------

BTN_CONTACTS = "Контакты"
BTN_FAQ = "Частые вопросы"
BTN_MANAGER = "Связаться с менеджером"

def main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [BTN_CONTACTS, BTN_FAQ],
            [BTN_MANAGER],
        ],
        resize_keyboard=True
    )

# ---------------------------------------------------
#                        TEXTS
# ---------------------------------------------------

def contacts_text() -> str:
    return (
        "📞 *Контакты PisKom:*\n\n"
        f"• {MANAGER_VLAD_NAME}: {MANAGER_VLAD_PHONE}\n"
        f"• {MANAGER_KONST_NAME}: {MANAGER_KONST_PHONE}\n"
        f"• Основной номер: {COMPANY_MAIN_PHONE}\n\n"
        f"✉️ Email: {COMPANY_EMAIL}\n"
        f"🔗 Telegram: {COMPANY_TG}\n"
        f"🌐 Сайт: {COMPANY_SITE}"
    )

def manager_text() -> str:
    return (
        "Если хотите, могу передать Вашу задачу менеджеру PisKom.\n\n"
        f"Либо сразу позвоните:\n"
        f"• {MANAGER_VLAD_NAME}: {MANAGER_VLAD_PHONE}\n"
        f"• {MANAGER_KONСТ_NAME}: {MANAGER_KONСТ_PHONE}\n\n"
        "Если удобнее, просто напишите номер телефона — мы аккуратно свяжемся в рабочее время."
    )

# ---------------------------------------------------
#                   FAQ BLOCK
# ---------------------------------------------------

FAQ = {
    "faq1": "⏱ *Сроки.* В среднем 2–5 месяцев. Зависит от площади, состояния объекта и формата работ.",
    "faq2": "💰 *Стоимость.* Бюджет фиксируем после утверждения проекта и сметы. Всё прозрачно, без скрытых доплат.",
    "faq3": "📦 *Материалы.* Можем взять комплектацию на себя: плитка, свет, мебель, двери, сантехника.",
    "faq4": "👷 *Контроль.* Инженер и руководитель проекта ведут объект, контролируют качество и сроки.",
    "faq5": "🧹 *Сдача объекта.* Передаём объект с финальной уборкой и проверкой всех узлов.",
}

def faq_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Сроки ремонта", callback_data="faq1")],
            [InlineKeyboardButton("Стоимость", callback_data="faq2")],
            [InlineKeyboardButton("Материалы", callback_data="faq3")],
            [InlineKeyboardButton("Контроль", callback_data="faq4")],
            [InlineKeyboardButton("Сдача объекта", callback_data="faq5")],
        ]
    )

# ---------------------------------------------------
#               PROFILE & SMETA HELPERS
# ---------------------------------------------------

def format_money(value: float) -> str:
    return f"{int(round(value)):,.0f}".replace(",", " ") + " ₽"

def update_profile_from_text(text: str, user_data: dict) -> None:
    profile = user_data.setdefault("profile", {})
    t = text.lower()

    # тип объекта
    if any(w in t for w in ("квартира", "апартам", "аппартам")):
        profile.setdefault("object_type", "квартира")
    elif any(w in t for w in ("дом", "коттедж", "таунхаус")):
        profile.setdefault("object_type", "дом")
    elif any(w in t for w in ("офис", "коммерч", "магазин", "кабинет")):
        profile.setdefault("object_type", "коммерция")

    # площадь
    m = re.search(r"(\d{2,4})\s*(м2|м²|кв\.м|кв м|кв)", t)
    if m:
        try:
            area = int(m.group(1))
            profile["area"] = area
        except ValueError:
            pass

    # бюджет (крупное число)
    m_budget = re.search(r"(\d[\d\s]{4,})", t)
    if m_budget:
        try:
            raw = m_budget.group(1)
            budget = int(raw.replace(" ", ""))
            if budget > 100_000:
                profile["budget"] = budget
        except ValueError:
            pass

def build_smeta_text(area: float) -> str:
    per_m2_min = 113_000
    per_m2_mid = 144_000
    per_m2_max = 175_000

    total_min = area * per_m2_min
    total_mid = area * per_m2_mid
    total_max = area * per_m2_max

    return (
        f"Если ориентироваться на премиальный уровень под ключ, при площади *{area} м²* сейчас обычно получается так:\n\n"
        f"• аккуратный минимум: ~{format_money(total_min)}\n"
        f"• комфортный диапазон: ~{format_money(total_mid)}\n"
        f"• верхняя планка: ~{format_money(total_max)}\n\n"
        "Это оценка. Точную смету лучше считать вместе с менеджером PisKom по конкретным материалам и задачам.\n"
        "Если хотите, могу передать Ваш запрос."
    )

def need_smeta_trigger(text: str, user_data: dict) -> bool:
    profile = user_data.get("profile") or {}
    area = profile.get("area")
    if not area:
        return False
    t = text.lower()
    keywords = ["смет", "стоимост", "цен", "по деньгам", "бюджет", "сколько будет стоить"]
    return any(k in t for k in keywords)

# ---------------------------------------------------
#                  LEADS STORAGE
# ---------------------------------------------------

def load_leads() -> list:
    if not os.path.exists(LEADS_FILE):
        return []
    try:
        with open(LEADS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def save_leads(leads: list) -> None:
    try:
        with open(LEADS_FILE, "w", encoding="utf-8") as f:
            json.dump(leads, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Ошибка сохранения leads.json:", e)

def add_lead(lead: dict) -> None:
    leads = load_leads()
    leads.append(lead)
    save_leads(leads)

def get_lead_stats():
    leads = load_leads()
    total = len(leads)
    now = datetime.now(timezone.utc)
    today = now.date()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    today_count = 0
    week_count = 0
    month_count = 0

    for lead in leads:
        ts = lead.get("created_at")
        if not ts:
            continue
        try:
            dt = datetime.fromisoformat(ts)
        except Exception:
            continue
        if dt.date() == today:
            today_count += 1
        if dt >= week_ago:
            week_count += 1
        if dt >= month_ago:
            month_count += 1

    return total, today_count, week_count, month_count, leads[-5:]

# ---------------------------------------------------
#               LEAD DETECTION & ANTISPAM
# ---------------------------------------------------

PHONE_REGEX = re.compile(
    r"(\+7|7|8)?[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}"
)

def extract_phones(text: str) -> list:
    return list({re.sub(r"\D", "", m.group(0)) for m in PHONE_REGEX.finditer(text)})

def is_spam(update: Update, user_data: dict) -> bool:
    now = datetime.now()
    last_time = user_data.get("last_message_time")
    user_data["last_message_time"] = now

    # слишком часто (<1 сек)
    if last_time and (now - last_time).total_seconds() < 1.0:
        return True

    # дубль подряд
    last_text = user_data.get("last_text")
    current_text = (update.message.text or "").strip()
    if last_text and last_text == current_text:
        return True

    user_data["last_text"] = current_text
    return False

async def maybe_create_lead(update: Update, context: ContextTypes.DEFAULT_TYPE, user_data: dict):
    text = update.message.text or ""
    phones = extract_phones(text)
    if not phones:
        return

    # защита от частых дублей лидов
    now = datetime.now()
    last_lead_time = user_data.get("last_lead_time")
    if last_lead_time and (now - last_lead_time).total_seconds() < 300:
        return

    user = update.effective_user
    profile = user_data.get("profile") or {}

    lead = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "user_id": user.id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phones": phones,
        "profile": profile,
        "source": "auto_from_dialog",
    }

    add_lead(lead)
    user_data["last_lead_time"] = now

    object_type = profile.get("object_type", "не указано")
    area = profile.get("area")
    budget = profile.get("budget")

    profile_lines = [f"Тип объекта: {object_type}"]
    if area:
        profile_lines.append(f"Площадь: {area} м²")
    if budget:
        profile_lines.append(f"Ориентир по бюджету: {format_money(budget)}")

    profile_text = "\n".join(profile_lines)

    msg = (
        "📥 *Новый лид из бота PisKom*\n\n"
        f"Пользователь: {user.first_name or ''} {user.last_name or ''} (@{user.username or 'нет username'})\n"
        f"ID: `{user.id}`\n\n"
        f"Телефоны: {', '.join(phones)}\n\n"
        f"{profile_text}"
    )

    try:
        await context.bot.send_message(
            chat_id=int(ADMIN_CHAT_ID),
            text=msg,
            parse_mode="Markdown",
        )
    except Exception as e:
        print("Ошибка отправки лида админу:", e)

    await update.message.reply_text(
        "Спасибо, контакт получил 🙌\n"
        "Передам менеджеру PisKom. Он свяжется с Вами в рабочее время.",
    )

# ---------------------------------------------------
#                AI DIALOG WITH MEMORY
# ---------------------------------------------------

async def ai_dialog(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
    user_text = update.message.text.strip()
    user_data = context.user_data

    update_profile_from_text(user_text, user_data)

    history = user_data.get("chat_history")
    if history is None:
        history = [{"role": "system", "content": SYSTEM_PROMPT}]

    history.append({"role": "user", "content": user_text})

    try:
        completion = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=history,
            max_tokens=250,
        )
        answer = completion.choices[0].message.content

        history.append({"role": "assistant", "content": answer})
        user_data["chat_history"] = history

        return answer

    except Exception as e:
        print("AI ERROR:", e)
        return "Кажется, ИИ чуть задумался. Давайте попробуем ещё раз чуть позже 🙂"

# ---------------------------------------------------
#                     START
# ---------------------------------------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.effective_user.first_name or "друзья"
    context.user_data.clear()

    await update.message.reply_text(
        f"Здравствуйте, {name}! Я {BOT_NAME} 🤖\n"
        "Если планируете ремонт или обновление интерьера — можете коротко описать объект и задачу, а дальше я помогу.",
        reply_markup=main_keyboard(),
    )

# ---------------------------------------------------
#                   /stats ДЛЯ АДМИНА
# ---------------------------------------------------

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if str(user_id) != str(ADMIN_CHAT_ID):
        await update.message.reply_text("Эта команда только для владельца бота.")
        return

    total, today, week, month, last_leads = get_lead_stats()

    lines = [
        "📊 Статистика лидов:",
        f"Всего: {total}",
        f"Сегодня: {today}",
        f"За 7 дней: {week}",
        f"За 30 дней: {month}",
        "",
        "Последние лиды:",
    ]

    if not last_leads:
        lines.append("пока нет данных.")
    else:
        for lead in last_leads:
            ts = lead.get("created_at", "")[:16].replace("T", " ")
            phones = ", ".join(lead.get("phones") or [])
            uname = lead.get("username") or "—"
            lines.append(f"{ts} | {phones} | @{uname}")

    await update.message.reply_text("\n".join(lines))

# ---------------------------------------------------
#                   TEXT HANDLER
# ---------------------------------------------------

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    user_data = context.user_data
    text = update.message.text.strip()

    # антиспам
    if is_spam(update, user_data):
        return

    # кнопки
    if text == BTN_CONTACTS:
        await update.message.reply_text(contacts_text(), parse_mode="Markdown")
        return

    if text == BTN_MANAGER:
        await update.message.reply_text(manager_text(), parse_mode="Markdown")
        return

    if text == BTN_FAQ:
        await update.message.reply_text(
            "Выберите, что интересует:",
            reply_markup=faq_keyboard(),
        )
        return

    # основной диалог с ИИ
    answer = await ai_dialog(update, context)
    await update.message.reply_text(answer, parse_mode="Markdown")

    # смета, если уже знаем площадь и клиент спрашивает про деньги
    if need_smeta_trigger(text, user_data):
        area = user_data.get("profile", {}).get("area")
        if area:
            smeta_text = build_smeta_text(area)
            await update.message.reply_text(smeta_text, parse_mode="Markdown")

    # авто-лид, если прилетел номер телефона
    await maybe_create_lead(update, context, user_data)

# ---------------------------------------------------
#                FAQ CALLBACK HANDLER
# ---------------------------------------------------

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data in FAQ:
        await query.edit_message_text(FAQ[query.data], parse_mode="Markdown")

# ---------------------------------------------------
#                     MAIN
# ---------------------------------------------------

def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    print("Бот запущен 🚀")
    app.run_polling()

if __name__ == "__main__":
    main()
