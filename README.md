# 📦 Welcome Pack Bot — Інструкція з налаштування

## Крок 1 — Telegram бот

1. Напишіть [@BotFather](https://t.me/BotFather) → `/newbot`
2. Отримайте **BOT_TOKEN**
3. Вставте його в `.env` або змінну середовища

---

## Крок 2 — Google Sheets API

### 2.1 Створіть проєкт у Google Cloud
1. Перейдіть на [console.cloud.google.com](https://console.cloud.google.com)
2. Створіть новий проєкт (або оберіть існуючий)
3. Увімкніть **Google Sheets API** і **Google Drive API**
   - APIs & Services → Enable APIs → пошук "Sheets", "Drive"

### 2.2 Створіть Service Account
1. APIs & Services → Credentials → **Create Credentials → Service Account**
2. Назвіть акаунт (наприклад `welcome-pack-bot`)
3. Після створення → вкладка **Keys** → **Add Key → JSON**
4. Завантажте файл і перейменуйте на `credentials.json`
5. Покладіть `credentials.json` поруч з `bot.py`

### 2.3 Створіть Google Таблицю
1. Відкрийте [sheets.google.com](https://sheets.google.com) → нова таблиця
2. Скопіюйте **ID** з URL:
   ```
   https://docs.google.com/spreadsheets/d/  <<<ЦЕ_ID>>>  /edit
   ```
3. Поділіться таблицею з email сервіс-акаунту (є у `credentials.json` → поле `client_email`)
   - Права: **Редактор**

---

## Крок 3 — Налаштування змінних

Створіть файл `.env` (або задайте змінні середовища):

```env
BOT_TOKEN=1234567890:AABBccDDeeFFggHH...
SPREADSHEET_ID=1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms
GOOGLE_CREDENTIALS_FILE=credentials.json
```

---

## Крок 4 — Замініть заглушки в bot.py

```python
# Відкрийте bot.py та відредагуйте:
ISSUERS = ["Марина К.", "Олег П.", "Катя Л.", "Іван С.", "Аліна М."]  # ← реальні імена
BUSINESSES = ["Бізнес А", "Бізнес Б", "Бізнес В", "Бізнес Г"]         # ← реальні назви
```

---

## Крок 5 — Запуск

```bash
# Встановіть залежності
pip install -r requirements.txt

# Запустіть бота
python bot.py
```

### Або через Docker:
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["python", "bot.py"]
```

---

## Структура Google Таблиці (автоствотюється ботом)

| Аркуш | Що зберігається |
|-------|----------------|
| **Повні паки** | Дата, Час, Ньюкамер, Хто видав, Бізнес, Розмір |
| **Окремі речі** | Дата, Час, Предмет, Розмір, Кількість |
| **Зведена** | Автоматичні підсумки (формули COUNTIF/SUMIF) |

> Аркуші створюються автоматично при першому записі.  
> Зведений аркуш — викличте `ensure_summary_sheet()` з `sheets.py` один раз вручну або додайте виклик у `main()`.

---

## Команди бота

| Команда | Дія |
|---------|-----|
| `/start` | Головне меню |
| `/cancel` | Скасувати поточну дію |

---

## Структура гілок бота

```
/start
├── 📦 Повний велкам пак
│   ├── Ім'я ньюкамера (текст)
│   ├── Хто видає (список кнопок)
│   ├── Бізнес (кнопки)
│   └── Розмір футболки (XS/S/M/L/XL)
│
└── 🔹 Окремі речі
    ├── 1️⃣ Взяти 1 одиницю
    │   ├── Футболка → розмір → запис
    │   └── Пакет / Наліпки / Пляшка → одразу запис
    │
    └── 📦 Взяти багато
        ├── Футболка → розмір → кількість (вручну) → запис
        └── Пакет / Наліпки / Пляшка → кількість (вручну) → запис
```
