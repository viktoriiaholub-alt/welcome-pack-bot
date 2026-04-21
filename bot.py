import logging
import os
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
import gspread
from google.oauth2.service_account import Credentials
import json

# ── Логування ─────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ── Конфіг (береться з env змінних на Render) ─────────────────
BOT_TOKEN      = os.environ["BOT_TOKEN"]
SPREADSHEET_ID = os.environ["SPREADSHEET_ID"]
GOOGLE_CREDS   = os.environ["GOOGLE_CREDS"]  # JSON рядок з ключем сервісного акаунту

# ── Дані мерчу ────────────────────────────────────────────────
ISSUERS = ["Марина К.", "Олег П.", "Катя Л.", "Іван С.", "Аліна М."]
ITEMS   = ["👕 Футболка", "🛍 Пакет", "🔖 Наліпки", "🍶 Пляшка"]
SIZES   = ["XS", "S", "M", "L", "XL"]

SHEET_NAME = "Merch Log"
HEADERS    = ["Дата", "Тип", "Ньюкамер", "Хто видав", "Предмет", "Розмір", "Кількість"]

def needs_size(item: str) -> bool:
    return "Футболка" in item

# ── Google Sheets ─────────────────────────────────────────────
def get_sheet():
    creds_dict = json.loads(GOOGLE_CREDS)
    creds = Credentials.from_service_account_info(
        creds_dict,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(SPREADSHEET_ID)
    try:
        sheet = spreadsheet.worksheet(SHEET_NAME)
    except gspread.WorksheetNotFound:
        sheet = spreadsheet.add_worksheet(SHEET_NAME, rows=1000, cols=20)
        sheet.append_row(HEADERS)
    return sheet

def save_to_sheet(row_type, newcomer, issuer, item, size, qty):
    try:
        sheet = get_sheet()
        # Якщо таблиця порожня — додаємо заголовки
        if sheet.row_count == 0 or sheet.cell(1, 1).value != "Дата":
            sheet.insert_row(HEADERS, 1)
        sheet.append_row([
            datetime.now().strftime("%d.%m.%Y %H:%M"),
            row_type, newcomer, issuer, item, size, qty,
        ])
        logger.info(f"Збережено: {row_type} | {newcomer} | {issuer} | {item} | {size} | {qty}")
    except Exception as e:
        logger.error(f"Помилка запису в таблицю: {e}")
        raise

# ── Клавіатури ────────────────────────────────────────────────
def main_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📦 Повний велком пак", callback_data="menu_full")],
        [InlineKeyboardButton("🔹 Окремі речі",       callback_data="menu_partial")],
    ])

def build_grid(items, prefix, back_callback=None):
    rows = []
    for i in range(0, len(items), 2):
        row = [InlineKeyboardButton(items[i], callback_data=f"{prefix}{i}")]
        if i + 1 < len(items):
            row.append(InlineKeyboardButton(items[i + 1], callback_data=f"{prefix}{i+1}"))
        rows.append(row)
    if back_callback:
        rows.append([InlineKeyboardButton("🔙 Назад", callback_data=back_callback)])
    return InlineKeyboardMarkup(rows)

def done_keyboard(back_target):
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("➕ Ще один",      callback_data=back_target),
        InlineKeyboardButton("🏠 Головне меню", callback_data="menu_main"),
    ]])

# ── /start ────────────────────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "👋 *Облік мерчу*\n\nОберіть дію:",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )

# ── Текстові повідомлення ─────────────────────────────────────
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    step = context.user_data.get("step")

    if step == "WAIT_NAME":
        if not text:
            await update.message.reply_text("⚠️ Ім'я не може бути порожнім. Введіть ще раз:")
            return
        context.user_data["newcomer"] = text
        context.user_data["step"]     = "WAIT_ISSUER"
        await update.message.reply_text(
            "🙋 Хто видає мерч?",
            reply_markup=build_grid(ISSUERS, "iss_"),
        )
        return

    if step == "WAIT_QTY":
        try:
            qty = int(text)
            assert qty > 0
        except (ValueError, AssertionError):
            await update.message.reply_text("⚠️ Введіть ціле число більше 0 (наприклад: 2):")
            return

        context.user_data["qty"]  = qty
        context.user_data["step"] = "WAIT_QTY_DONE"
        item = ITEMS[context.user_data.get("item_index", 0)]

        if needs_size(item):
            await update.message.reply_text(
                "👕 Оберіть розмір:",
                reply_markup=build_grid(SIZES, "bsize_"),
            )
        else:
            newcomer = context.user_data.get("newcomer", "—")
            issuer   = context.user_data.get("issuer",   "—")
            context.user_data.clear()
            save_to_sheet("Декілька", newcomer, issuer, item, "—", qty)
            await update.message.reply_text(
                f"✅ *Збережено!*\n\n👤 Ньюкамер: {newcomer}\n🙋 Видав: {issuer}\n📦 {item} × {qty}",
                parse_mode="Markdown",
                reply_markup=done_keyboard("menu_partial"),
            )
        return

    await update.message.reply_text("⚠️ Скористайтесь кнопками або введіть /start")

# ── Кнопки ────────────────────────────────────────────────────
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    # Головне меню
    if data == "menu_main":
        context.user_data.clear()
        await query.edit_message_text(
            "👋 *Облік мерчу*\n\nОберіть дію:",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(),
        )
        return

    # ── Повний пак ────────────────────────────────────────────
    if data == "menu_full":
        context.user_data.clear()
        context.user_data["flow"] = "full"
        context.user_data["step"] = "WAIT_NAME"
        await query.edit_message_text(
            "📦 *Повний велком пак*\n\n✏️ Напишіть ім'я ньюкамера:",
            parse_mode="Markdown",
        )
        return

    # Хто видає
    if data.startswith("iss_"):
        idx = int(data.replace("iss_", ""))
        context.user_data["issuer"] = ISSUERS[idx]
        context.user_data["step"]   = "WAIT_ITEM"

        if context.user_data.get("flow") == "full":
            await query.edit_message_text(
                "👕 Розмір футболки:",
                reply_markup=build_grid(SIZES, "fsize_"),
            )
        else:
            await query.edit_message_text(
                "📦 Що видаємо?",
                reply_markup=build_grid(ITEMS, "sitem_", back_callback="menu_partial"),
            )
        return

    # Розмір для повного паку
    if data.startswith("fsize_"):
        idx      = int(data.replace("fsize_", ""))
        size     = SIZES[idx]
        newcomer = context.user_data.get("newcomer", "—")
        issuer   = context.user_data.get("issuer",   "—")
        context.user_data.clear()
        save_to_sheet("Повний пак", newcomer, issuer, "Повний набір", size, 1)
        await query.edit_message_text(
            f"✅ *Збережено!*\n\n👤 Ньюкамер: {newcomer}\n🙋 Видав: {issuer}\n📦 Повний пак, розмір: {size}",
            parse_mode="Markdown",
            reply_markup=done_keyboard("menu_full"),
        )
        return

    # ── Окремі речі ───────────────────────────────────────────
    if data == "menu_partial":
        context.user_data.clear()
        context.user_data["flow"] = "partial"
        context.user_data["step"] = "WAIT_NAME"
        await query.edit_message_text(
            "📦 *Окремі речі*\n\n✏️ Напишіть ім'я ньюкамера:",
            parse_mode="Markdown",
        )
        return

    # Вибір предмету (1 шт.)
    if data.startswith("sitem_"):
        idx  = int(data.replace("sitem_", ""))
        item = ITEMS[idx]
        context.user_data["item_index"] = idx

        if needs_size(item):
            await query.edit_message_text(
                "👕 Оберіть розмір:",
                reply_markup=build_grid(SIZES, "ssize_"),
            )
        else:
            newcomer = context.user_data.get("newcomer", "—")
            issuer   = context.user_data.get("issuer",   "—")
            context.user_data.clear()
            save_to_sheet("Окремо", newcomer, issuer, item, "—", 1)
            await query.edit_message_text(
                f"✅ *Збережено!*\n\n👤 Ньюкамер: {newcomer}\n🙋 Видав: {issuer}\n📦 {item} × 1",
                parse_mode="Markdown",
                reply_markup=done_keyboard("menu_partial"),
            )
        return

    # Розмір для 1 речі
    if data.startswith("ssize_"):
        idx      = int(data.replace("ssize_", ""))
        size     = SIZES[idx]
        item     = ITEMS[context.user_data.get("item_index", 0)]
        newcomer = context.user_data.get("newcomer", "—")
        issuer   = context.user_data.get("issuer",   "—")
        context.user_data.clear()
        save_to_sheet("Окремо", newcomer, issuer, item, size, 1)
        await query.edit_message_text(
            f"✅ *Збережено!*\n\n👤 Ньюкамер: {newcomer}\n🙋 Видав: {issuer}\n📦 {item} (розмір {size}) × 1",
            parse_mode="Markdown",
            reply_markup=done_keyboard("menu_partial"),
        )
        return

    # Декілька речей — вибір предмету
    if data == "menu_many":
        await query.edit_message_text(
            "📦 Що видаємо?",
            reply_markup=build_grid(ITEMS, "mitem_", back_callback="menu_partial"),
        )
        return

    if data.startswith("mitem_"):
        idx  = int(data.replace("mitem_", ""))
        item = ITEMS[idx]
        context.user_data["item_index"] = idx
        context.user_data["step"]       = "WAIT_QTY"
        await query.edit_message_text(
            f"🔢 Обрано: *{item}*\n\n✏️ Напишіть кількість цифрою:",
            parse_mode="Markdown",
        )
        return

    # Розмір після введення кількості
    if data.startswith("bsize_"):
        idx      = int(data.replace("bsize_", ""))
        size     = SIZES[idx]
        item     = ITEMS[context.user_data.get("item_index", 0)]
        qty      = context.user_data.get("qty", 1)
        newcomer = context.user_data.get("newcomer", "—")
        issuer   = context.user_data.get("issuer",   "—")
        context.user_data.clear()
        save_to_sheet("Декілька", newcomer, issuer, item, size, qty)
        await query.edit_message_text(
            f"✅ *Збережено!*\n\n👤 Ньюкамер: {newcomer}\n🙋 Видав: {issuer}\n📦 {item} (розмір {size}) × {qty}",
            parse_mode="Markdown",
            reply_markup=done_keyboard("menu_partial"),
        )
        return

# ── Запуск ────────────────────────────────────────────────────
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    port = int(os.environ.get("PORT", 8443))
    webhook_url = os.environ.get("WEBHOOK_URL")  # наприклад: https://your-app.onrender.com

    if webhook_url:
        logger.info(f"Запуск через webhook: {webhook_url}")
        app.run_webhook(
            listen="0.0.0.0",
            port=port,
            webhook_url=f"{webhook_url}/webhook",
        )
    else:
        logger.info("Запуск через polling (локально)")
        app.run_polling()

if __name__ == "__main__":
    main()
