import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)
from sheets import log_full_pack, log_partial_items

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# ── Заглушки — замініть на реальні дані ──────────────────────────────────────
ISSUERS = ["Марина К.", "Олег П.", "Катя Л.", "Іван С.", "Аліна М."]
BUSINESSES = ["Бізнес А", "Бізнес Б", "Бізнес В", "Бізнес Г"]
SHIRT_SIZES = ["XS", "S", "M", "L", "XL"]
PACK_ITEMS = ["👕 Футболка", "🛍 Пакет", "🔖 Наліпки", "🍶 Пляшка"]
PACK_ITEMS_KEYS = ["shirt", "bag", "stickers", "bottle"]
# ─────────────────────────────────────────────────────────────────────────────

# Стани для ConversationHandler — гілка 1 (повний пак)
(
    FULL_NEWCOMER_NAME,
    FULL_ISSUER,
    FULL_BUSINESS,
    FULL_SHIRT_SIZE,
) = range(4)

# Стани — гілка 2a (1 одиниця)
(
    SINGLE_ITEM_CHOICE,
    SINGLE_SHIRT_SIZE,
) = range(10, 12)

# Стани — гілка 2b (багато одиниць)
(
    BULK_ITEM_CHOICE,
    BULK_SHIRT_SIZE,
    BULK_QUANTITY,
) = range(20, 23)

# Головне меню
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    keyboard = [
        [InlineKeyboardButton("📦 Повний велкам пак", callback_data="menu_full")],
        [InlineKeyboardButton("🔹 Взяти окремі речі", callback_data="menu_partial")],
    ]
    text = (
        "👋 *Облік велкам паків*\n\n"
        "Оберіть дію:"
    )
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ═══════════════════════════════════════════════════════════════
#  ГІЛКА 1 — ПОВНИЙ ВЕЛКАМ ПАК
# ═══════════════════════════════════════════════════════════════

async def full_pack_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["flow"] = "full"
    await query.edit_message_text(
        "📦 *Повний велкам пак*\n\n✏️ Введіть ім'я ньюкамера:",
        parse_mode="Markdown"
    )
    return FULL_NEWCOMER_NAME

async def full_newcomer_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["newcomer"] = update.message.text.strip()
    keyboard = [[InlineKeyboardButton(name, callback_data=f"issuer_{name}")] for name in ISSUERS]
    keyboard.append([InlineKeyboardButton("🏠 Головне меню", callback_data="home")])
    await update.message.reply_text(
        f"👤 Ньюкамер: *{context.user_data['newcomer']}*\n\nХто видає велком пак?",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return FULL_ISSUER

async def full_issuer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    issuer = query.data.replace("issuer_", "")
    context.user_data["issuer"] = issuer
    keyboard = [[InlineKeyboardButton(b, callback_data=f"biz_{b}")] for b in BUSINESSES]
    keyboard.append([InlineKeyboardButton("🏠 Головне меню", callback_data="home")])
    await query.edit_message_text(
        f"👤 Ньюкамер: *{context.user_data['newcomer']}*\n"
        f"🙋 Видає: *{issuer}*\n\n"
        f"Оберіть бізнес:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return FULL_BUSINESS

async def full_business(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    biz = query.data.replace("biz_", "")
    context.user_data["business"] = biz
    keyboard = [
        [InlineKeyboardButton(s, callback_data=f"size_{s}") for s in SHIRT_SIZES]
    ]
    keyboard.append([InlineKeyboardButton("🏠 Головне меню", callback_data="home")])
    await query.edit_message_text(
        f"👤 Ньюкамер: *{context.user_data['newcomer']}*\n"
        f"🙋 Видає: *{context.user_data['issuer']}*\n"
        f"🏢 Бізнес: *{biz}*\n\n"
        f"Оберіть розмір футболки:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return FULL_SHIRT_SIZE

async def full_shirt_size(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    size = query.data.replace("size_", "")
    context.user_data["shirt_size"] = size
    d = context.user_data

    # Записуємо в Google Sheets
    try:
        log_full_pack(
            newcomer=d["newcomer"],
            issuer=d["issuer"],
            business=d["business"],
            shirt_size=size
        )
        sheets_status = "✅ Записано в таблицю"
    except Exception as e:
        logger.error(f"Sheets error: {e}")
        sheets_status = "⚠️ Помилка запису в таблицю"

    keyboard = [
        [InlineKeyboardButton("📦 Ще один повний пак", callback_data="menu_full")],
        [InlineKeyboardButton("🏠 Головне меню", callback_data="home")],
    ]
    await query.edit_message_text(
        f"🎉 *Дякую за заповнення!*\n\n"
        f"👤 Ньюкамер: *{d['newcomer']}*\n"
        f"🙋 Видає: *{d['issuer']}*\n"
        f"🏢 Бізнес: *{d['business']}*\n"
        f"👕 Розмір: *{size}*\n\n"
        f"{sheets_status}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════════
#  ГІЛКА 2 — ВИБІР: 1 ОДИНИЦЯ або БАГАТО
# ═══════════════════════════════════════════════════════════════

async def partial_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = [
        [InlineKeyboardButton("1️⃣ Взяти 1 одиницю", callback_data="partial_single")],
        [InlineKeyboardButton("📦 Взяти багато", callback_data="partial_bulk")],
        [InlineKeyboardButton("🏠 Головне меню", callback_data="home")],
    ]
    await query.edit_message_text(
        "🔹 *Окремі речі з велкаму*\n\nЯк берете?",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

# ── 2a: 1 одиниця ────────────────────────────────────────────

async def single_item_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["flow"] = "single"
    context.user_data["selected_item"] = None
    keyboard = [
        [InlineKeyboardButton("👕 Футболка", callback_data="sitem_shirt")],
        [InlineKeyboardButton("🛍 Пакет", callback_data="sitem_bag")],
        [InlineKeyboardButton("🔖 Наліпки", callback_data="sitem_stickers")],
        [InlineKeyboardButton("🍶 Пляшка", callback_data="sitem_bottle")],
        [InlineKeyboardButton("🔙 Назад", callback_data="menu_partial")],
    ]
    await query.edit_message_text(
        "1️⃣ *Взяти 1 одиницю*\n\nЩо берете?",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return SINGLE_ITEM_CHOICE

async def single_item_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    item_key = query.data.replace("sitem_", "")
    context.user_data["item_key"] = item_key
    item_labels = {"shirt": "👕 Футболка", "bag": "🛍 Пакет", "stickers": "🔖 Наліпки", "bottle": "🍶 Пляшка"}
    context.user_data["item_label"] = item_labels[item_key]

    if item_key == "shirt":
        keyboard = [[InlineKeyboardButton(s, callback_data=f"ssize_{s}") for s in SHIRT_SIZES]]
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="partial_single")])
        await query.edit_message_text(
            "👕 Оберіть розмір футболки:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        return SINGLE_SHIRT_SIZE
    else:
        # Не футболка — одразу записуємо
        await _save_single(query, context, size=None)
        return ConversationHandler.END

async def single_shirt_size(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    size = query.data.replace("ssize_", "")
    context.user_data["shirt_size"] = size
    await _save_single(query, context, size=size)
    return ConversationHandler.END

async def _save_single(query, context, size):
    d = context.user_data
    item_label = d.get("item_label", "")
    item_key = d.get("item_key", "")
    shirt_size = size or "—"

    try:
        log_partial_items(items={item_key: 1}, shirt_size=shirt_size if item_key == "shirt" else None)
        sheets_status = "✅ Записано в таблицю"
    except Exception as e:
        logger.error(f"Sheets error: {e}")
        sheets_status = "⚠️ Помилка запису в таблицю"

    size_line = f"\n👕 Розмір: *{size}*" if size else ""
    keyboard = [
        [InlineKeyboardButton("🔹 Ще взяти", callback_data="menu_partial")],
        [InlineKeyboardButton("🏠 Головне меню", callback_data="home")],
    ]
    await query.edit_message_text(
        f"✅ *Зафіксовано!*\n\n"
        f"Предмет: *{item_label}*{size_line}\n"
        f"Кількість: *1*\n\n"
        f"{sheets_status}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

# ── 2b: Багато одиниць ───────────────────────────────────────

async def bulk_item_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["flow"] = "bulk"
    context.user_data["bulk_quantities"] = {}
    keyboard = [
        [InlineKeyboardButton("👕 Футболка", callback_data="bitem_shirt")],
        [InlineKeyboardButton("🛍 Пакет", callback_data="bitem_bag")],
        [InlineKeyboardButton("🔖 Наліпки", callback_data="bitem_stickers")],
        [InlineKeyboardButton("🍶 Пляшка", callback_data="bitem_bottle")],
        [InlineKeyboardButton("🔙 Назад", callback_data="menu_partial")],
    ]
    await query.edit_message_text(
        "📦 *Взяти багато одиниць*\n\nЩо берете?",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return BULK_ITEM_CHOICE

async def bulk_item_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    item_key = query.data.replace("bitem_", "")
    context.user_data["item_key"] = item_key
    item_labels = {"shirt": "👕 Футболка", "bag": "🛍 Пакет", "stickers": "🔖 Наліпки", "bottle": "🍶 Пляшка"}
    context.user_data["item_label"] = item_labels[item_key]

    if item_key == "shirt":
        keyboard = [[InlineKeyboardButton(s, callback_data=f"bsize_{s}") for s in SHIRT_SIZES]]
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="partial_bulk")])
        await query.edit_message_text(
            "👕 Оберіть розмір футболки:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        return BULK_SHIRT_SIZE
    else:
        context.user_data["shirt_size"] = None
        await query.edit_message_text(
            f"*{item_labels[item_key]}*\n\n✏️ Введіть кількість:",
            parse_mode="Markdown"
        )
        return BULK_QUANTITY

async def bulk_shirt_size(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    size = query.data.replace("bsize_", "")
    context.user_data["shirt_size"] = size
    await query.edit_message_text(
        f"👕 Футболка, розмір *{size}*\n\n✏️ Введіть кількість:",
        parse_mode="Markdown"
    )
    return BULK_QUANTITY

async def bulk_quantity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text.isdigit() or int(text) < 1:
        await update.message.reply_text("❌ Введіть ціле число більше 0:")
        return BULK_QUANTITY

    qty = int(text)
    d = context.user_data
    item_key = d["item_key"]
    item_label = d["item_label"]
    shirt_size = d.get("shirt_size")

    try:
        log_partial_items(items={item_key: qty}, shirt_size=shirt_size)
        sheets_status = "✅ Записано в таблицю"
    except Exception as e:
        logger.error(f"Sheets error: {e}")
        sheets_status = "⚠️ Помилка запису в таблицю"

    size_line = f"\n👕 Розмір: *{shirt_size}*" if shirt_size else ""
    keyboard = [
        [InlineKeyboardButton("📦 Ще взяти багато", callback_data="partial_bulk")],
        [InlineKeyboardButton("🏠 Головне меню", callback_data="home")],
    ]
    await update.message.reply_text(
        f"✅ *Зафіксовано!*\n\n"
        f"Предмет: *{item_label}*{size_line}\n"
        f"Кількість: *{qty}*\n\n"
        f"{sheets_status}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════════
#  ГЛОБАЛЬНІ ХЕНДЛЕРИ
# ═══════════════════════════════════════════════════════════════

async def home_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await start(update, context)
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("❌ Скасовано. /start — повернутись у меню.")
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════════
#  ЗАПУСК
# ═══════════════════════════════════════════════════════════════

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Хендлер головного меню
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(home_callback, pattern="^home$"))
    app.add_handler(CallbackQueryHandler(partial_menu, pattern="^menu_partial$"))

    # Гілка 1 — повний пак
    full_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(full_pack_start, pattern="^menu_full$")],
        states={
            FULL_NEWCOMER_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, full_newcomer_name)],
            FULL_ISSUER: [CallbackQueryHandler(full_issuer, pattern="^issuer_")],
            FULL_BUSINESS: [CallbackQueryHandler(full_business, pattern="^biz_")],
            FULL_SHIRT_SIZE: [CallbackQueryHandler(full_shirt_size, pattern="^size_")],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(home_callback, pattern="^home$"),
        ],
        allow_reentry=True,
    )

    # Гілка 2a — 1 одиниця
    single_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(single_item_start, pattern="^partial_single$")],
        states={
            SINGLE_ITEM_CHOICE: [CallbackQueryHandler(single_item_choice, pattern="^sitem_")],
            SINGLE_SHIRT_SIZE: [CallbackQueryHandler(single_shirt_size, pattern="^ssize_")],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(home_callback, pattern="^home$"),
        ],
        allow_reentry=True,
    )

    # Гілка 2b — багато одиниць
    bulk_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(bulk_item_start, pattern="^partial_bulk$")],
        states={
            BULK_ITEM_CHOICE: [CallbackQueryHandler(bulk_item_choice, pattern="^bitem_")],
            BULK_SHIRT_SIZE: [CallbackQueryHandler(bulk_shirt_size, pattern="^bsize_")],
            BULK_QUANTITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, bulk_quantity)],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(home_callback, pattern="^home$"),
        ],
        allow_reentry=True,
    )

    app.add_handler(full_conv)
    app.add_handler(single_conv)
    app.add_handler(bulk_conv)

    logger.info("Бот запущено...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
