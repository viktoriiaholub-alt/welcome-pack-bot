"""
Google Sheets інтеграція для велкам паків.

Структура таблиці:
  Аркуш 1 "Повні паки":  Дата | Час | Ньюкамер | Хто видав | Бізнес | Розмір футболки
  Аркуш 2 "Окремі речі": Дата | Час | Предмет  | Розмір    | К-сть
  Аркуш 3 "Зведена":     автоматичні підсумки через формули (дивіться README)
"""

import os
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

SPREADSHEET_ID = os.getenv("SPREADSHEET_ID", "YOUR_SPREADSHEET_ID_HERE")
CREDENTIALS_FILE = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")

ITEM_LABELS = {
    "shirt": "Футболка",
    "bag": "Пакет",
    "stickers": "Наліпки",
    "bottle": "Пляшка",
}

def _get_sheet():
    creds = Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=SCOPES)
    client = gspread.authorize(creds)
    return client.open_by_key(SPREADSHEET_ID)

def _now():
    now = datetime.now()
    return now.strftime("%d.%m.%Y"), now.strftime("%H:%M")

def log_full_pack(newcomer: str, issuer: str, business: str, shirt_size: str):
    """Записує видачу повного велкам паку в аркуш 'Повні паки'."""
    spreadsheet = _get_sheet()
    try:
        sheet = spreadsheet.worksheet("Повні паки")
    except gspread.WorksheetNotFound:
        sheet = spreadsheet.add_worksheet("Повні паки", rows=1000, cols=10)
        sheet.append_row(["Дата", "Час", "Ньюкамер", "Хто видав", "Бізнес", "Розмір футболки"])

    date, time = _now()
    sheet.append_row([date, time, newcomer, issuer, business, shirt_size])

def log_partial_items(items: dict, shirt_size: str = None):
    """
    Записує взяті окремі предмети в аркуш 'Окремі речі'.
    items = {"shirt": 2, "bag": 1, ...}
    """
    spreadsheet = _get_sheet()
    try:
        sheet = spreadsheet.worksheet("Окремі речі")
    except gspread.WorksheetNotFound:
        sheet = spreadsheet.add_worksheet("Окремі речі", rows=1000, cols=10)
        sheet.append_row(["Дата", "Час", "Предмет", "Розмір", "Кількість"])

    date, time = _now()
    for key, qty in items.items():
        if qty > 0:
            label = ITEM_LABELS.get(key, key)
            size = shirt_size if key == "shirt" else "—"
            sheet.append_row([date, time, label, size, qty])

def ensure_summary_sheet():
    """
    Створює аркуш 'Зведена' з формулами підрахунку, якщо його немає.
    Викличте один раз при першому запуску бота.
    """
    spreadsheet = _get_sheet()
    try:
        sheet = spreadsheet.worksheet("Зведена")
        return  # вже існує
    except gspread.WorksheetNotFound:
        sheet = spreadsheet.add_worksheet("Зведена", rows=50, cols=10)

    # Заголовки
    sheet.update("A1", [
        ["📊 Зведена статистика велкам паків"],
        [],
        ["ПОВНІ ПАКИ"],
        ["Загальна кількість", "=COUNTA('Повні паки'!C2:C)"],
        [],
        ["По бізнесах:"],
        ["Бізнес А", "=COUNTIF('Повні паки'!E2:E,\"Бізнес А\")"],
        ["Бізнес Б", "=COUNTIF('Повні паки'!E2:E,\"Бізнес Б\")"],
        ["Бізнес В", "=COUNTIF('Повні паки'!E2:E,\"Бізнес В\")"],
        ["Бізнес Г", "=COUNTIF('Повні паки'!E2:E,\"Бізнес Г\")"],
        [],
        ["По розмірах (повні паки):"],
        ["XS", "=COUNTIF('Повні паки'!F2:F,\"XS\")"],
        ["S",  "=COUNTIF('Повні паки'!F2:F,\"S\")"],
        ["M",  "=COUNTIF('Повні паки'!F2:F,\"M\")"],
        ["L",  "=COUNTIF('Повні паки'!F2:F,\"L\")"],
        ["XL", "=COUNTIF('Повні паки'!F2:F,\"XL\")"],
        [],
        ["ОКРЕМІ РЕЧІ"],
        ["Футболки (загалом)",  "=SUMIF('Окремі речі'!C2:C,\"Футболка\",'Окремі речі'!E2:E)"],
        ["  XS",  "=SUMIFS('Окремі речі'!E2:E,'Окремі речі'!C2:C,\"Футболка\",'Окремі речі'!D2:D,\"XS\")"],
        ["  S",   "=SUMIFS('Окремі речі'!E2:E,'Окремі речі'!C2:C,\"Футболка\",'Окремі речі'!D2:D,\"S\")"],
        ["  M",   "=SUMIFS('Окремі речі'!E2:E,'Окремі речі'!C2:C,\"Футболка\",'Окремі речі'!D2:D,\"M\")"],
        ["  L",   "=SUMIFS('Окремі речі'!E2:E,'Окремі речі'!C2:C,\"Футболка\",'Окреміречі'!D2:D,\"L\")"],
        ["  XL",  "=SUMIFS('Окремі речі'!E2:E,'Окремі речі'!C2:C,\"Футболка\",'Окремі речі'!D2:D,\"XL\")"],
        ["Пакетів",  "=SUMIF('Окремі речі'!C2:C,\"Пакет\",'Окремі речі'!E2:E)"],
        ["Наліпок",  "=SUMIF('Окремі речі'!C2:C,\"Наліпки\",'Окремі речі'!E2:E)"],
        ["Пляшок",   "=SUMIF('Окремі речі'!C2:C,\"Пляшка\",'Окремі речі'!E2:E)"],
    ])
