import logging
import sqlite3
import random
import os
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from dotenv import load_dotenv

# Carrega variáveis do arquivo .env (usado localmente)
load_dotenv()

# ===== CONFIGURATION =====
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable is required!")

DB_NAME = "/tmp/diabetes_bot.db"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)


# ===== DATABASE FUNCTIONS =====
def init_database():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE NOT NULL,
            username TEXT,
            first_name TEXT NOT NULL,
            last_name TEXT,
            diabetes_type INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS interactions (
            interaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            command TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS achievements (
            achievement_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            achieved_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, title)
        )
    ''')

    conn.commit()
    conn.close()
    logger.info("✅ Database initialized successfully!")


def get_user_id(telegram_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users WHERE telegram_id = ?", (telegram_id,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


def register_user(telegram_id, username, first_name, last_name):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR IGNORE INTO users (telegram_id, username, first_name, last_name)
        VALUES (?, ?, ?, ?)
    ''', (telegram_id, username, first_name, last_name))
    conn.commit()
    conn.close()


def log_interaction(telegram_id, command):
    user_id = get_user_id(telegram_id)
    if user_id is None:
        return
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO interactions (user_id, command) VALUES (?, ?)
    ''', (user_id, command))
    conn.commit()
    conn.close()


def set_diabetes_type(telegram_id, diabetes_type):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE users SET diabetes_type = ? WHERE telegram_id = ?
    ''', (diabetes_type, telegram_id))
    conn.commit()
    conn.close()


def get_interaction_count(telegram_id):
    user_id = get_user_id(telegram_id)
    if user_id is None:
        return 0
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM interactions WHERE user_id = ?", (user_id,))
    count = cursor.fetchone()[0]
    conn.close()
    return count


def get_favorite_command(telegram_id):
    user_id = get_user_id(telegram_id)
    if user_id is None:
        return None, 0
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT command, COUNT(*) as count
        FROM interactions
        WHERE user_id = ?
        GROUP BY command
        ORDER BY count DESC
        LIMIT 1
    ''', (user_id,))
    row = cursor.fetchone()
    conn.close()
    return (row[0], row[1]) if row else (None, 0)


def unlock_achievement(telegram_id, title, description):
    user_id = get_user_id(telegram_id)
    if user_id is None:
        return
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR IGNORE INTO achievements (user_id, title, description)
        VALUES (?, ?, ?)
    ''', (user_id, title, description))
    conn.commit()
    conn.close()


def get_achievements(telegram_id):
    user_id = get_user_id(telegram_id)
    if user_id is None:
        return []
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT title, description, achieved_at FROM achievements
        WHERE user_id = ?
        ORDER BY achieved_at
    ''', (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return rows


# ===== COMMAND HANDLERS =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register_user(user.id, user.username or "", user.first_name or "User", user.last_name or "")
    log_interaction(user.id, "/start")

    count = get_interaction_count(user.id)
    if count >= 5:
        unlock_achievement(user.id, "Diabetes Explorer", "Used the bot 5+ times!")

    await update.message.reply_text(
        f"👋 *Welcome, {user.first_name}!* I'm your *Diabetes Drinks Assistant* 🍹\n\n"
        "I help you stay healthy with smart drink choices, daily tips, and emergency support.\n\n"
        "💡 Use /help to see all commands!",
        parse_mode="Markdown"
    )


async def drinks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    log_interaction(user.id, "/drinks")

    text = """
🍹 *RECOMMENDED DRINKS FOR DIABETICS*

✅ *SAFE TO DRINK:*
• Water (plain or sparkling)
• Unsweetened green/black/herbal teas
• Black coffee (no sugar)
• Skim milk or unsweetened plant milk
• Kefir or unsweetened yogurt drinks

🚫 *AVOID:*
• Sugary sodas, juices, energy drinks
• Sweetened coffee/tea
• Alcoholic beverages (limit strictly)

*Based on Russian Diabetes Nutrition Guidelines* 🇷🇺
"""
    await update.message.reply_text(text, parse_mode="Markdown")


async def suggest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    log_interaction(user.id, "/suggest")

    tips = [
        "💧 *Hydration Tip:* Drink a glass of water before meals to help control blood sugar and appetite.",
        "🍵 *Tea Benefit:* Green tea may improve insulin sensitivity—try 1–2 cups daily!",
        "🥛 *Gut Health:* Unsweetened kefir supports gut flora, which is linked to better glucose control.",
        "⏰ *Consistency:* Try to drink water at the same times each day to build healthy habits.",
        "🚫 *Sugar Alert:* Always check labels—even 'healthy' drinks can hide added sugars!",
        "❄️ *Cold Water:* Some studies suggest cold water may slightly boost metabolism. Stay refreshed!",
    ]
    await update.message.reply_text(random.choice(tips), parse_mode="Markdown")


async def mystats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    log_interaction(user.id, "/mystats")

    total = get_interaction_count(user.id)
    fav_cmd, fav_count = get_favorite_command(user.id)

    stats = f"""
📊 *Your Statistics*

• Total commands used: *{total}*
• Favorite command: *{fav_cmd or 'None'}*
• Times used: *{fav_count}*

🔔 *Tip:* Use the bot daily to unlock achievements!
"""
    await update.message.reply_text(stats, parse_mode="Markdown")


async def setdiabetes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    log_interaction(user.id, "/setdiabetes")

    if not context.args:
        await update.message.reply_text(
            "🩺 Please specify your diabetes type:\n"
            "• `/setdiabetes 1` for Type 1\n"
            "• `/setdiabetes 2` for Type 2",
            parse_mode="Markdown"
        )
        return

    try:
        dtype = int(context.args[0])
        if dtype not in [1, 2]:
            raise ValueError
        set_diabetes_type(user.id, dtype)
        msg = "✅ *Diabetes type set:* Type 1" if dtype == 1 else "✅ *Diabetes type set:* Type 2"
        await update.message.reply_text(msg, parse_mode="Markdown")
    except (ValueError, IndexError):
        await update.message.reply_text("❌ Invalid input. Use `/setdiabetes 1` or `/setdiabetes 2`.", parse_mode="Markdown")


async def achievements(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    log_interaction(user.id, "/achievements")

    user_achievements = get_achievements(user.id)
    if not user_achievements:
        await update.message.reply_text("🏆 *No achievements yet!*\n\nUse the bot more to unlock rewards!", parse_mode="Markdown")
        return

    text = "🏆 *Your Achievements*\n\n"
    for title, desc, date in user_achievements:
        date_str = datetime.fromisoformat(date).strftime("%d/%m/%Y")
        text += f"🥇 *{title}*\n   {desc}\n   📅 {date_str}\n\n"

    await update.message.reply_text(text, parse_mode="Markdown")


async def emergency(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    log_interaction(user.id, "/emergency")

    text = """
🚨 *DIABETES EMERGENCY GUIDANCE*

⚠️ *If blood sugar is very LOW (<70 mg/dL):*
• Consume 15g fast-acting carbs: 
  - 4 oz fruit juice
  - 3–4 glucose tablets
  - 1 tbsp honey
• Wait 15 minutes, recheck.
• If still low, repeat.
• Eat a snack/meal after.

⚠️ *If blood sugar is very HIGH (>250 mg/dL with symptoms):*
• Check for ketones (if Type 1)
• Hydrate with water
• Contact your doctor immediately

🩺 *This is not medical advice.* Always consult a healthcare professional!

🚑 *In Russia:* Call 103 for emergency medical help.
"""
    await update.message.reply_text(text, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    log_interaction(update.effective_user.id, "/help")
    help_text = """
🆘 *Help - Diabetes Drinks Bot*

/start — Welcome message  
/drinks — Safe & unsafe drinks  
/suggest — Daily health tip  
/mystats — Your usage stats  
/setdiabetes — Set your type (1 or 2)  
/achievements — View unlocked rewards  
/emergency — Critical guidance  
/water_reminder — Hydration tip  
/nutrition_tip — Extra dietary advice  
/about — Learn about this bot  

💡 Always consult your doctor before making health changes.
"""
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    log_interaction(update.effective_user.id, "/about")
    about_text = """
ℹ️ *About Diabetes Drinks Bot*

This bot provides evidence-based drink recommendations and daily tips for people with diabetes, aligned with **Russian clinical nutrition guidelines**.

🎯 Goals:
• Promote safe hydration
• Prevent sugary drink consumption
• Support daily healthy habits

🔒 Your data is stored locally and never shared.

🇷🇺 Developed with ❤️ for the diabetes community in Russia and beyond.

*Not a substitute for professional medical advice.*
"""
    await update.message.reply_text(about_text, parse_mode="Markdown")


async def water_reminder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    log_interaction(update.effective_user.id, "/water_reminder")
    tips = [
        "💧 *Reminder:* You’ve probably forgotten to drink water today—take a sip now!",
        "🚰 *Hydration Check:* Aim for 6–8 glasses of water daily. How many have you had?",
        "🧊 *Cold Water Trick:* Keep a full water bottle in the fridge—it’s more tempting to drink!"
    ]
    await update.message.reply_text(random.choice(tips), parse_mode="Markdown")


async def nutrition_tip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    log_interaction(update.effective_user.id, "/nutrition_tip")
    tips = [
        "🥗 *Fiber First:* Eat fiber-rich foods (veggies, legumes) before carbs to slow glucose spikes.",
        "🍎 *Fruit Smart:* Choose whole fruits over juice—fiber reduces sugar impact.",
        "🥜 *Healthy Fats:* Add a handful of nuts to meals—they improve satiety and glucose control.",
        "🥣 *Meal Order:* Eat proteins & veggies before carbs—studies show it lowers post-meal glucose!"
    ]
    await update.message.reply_text(random.choice(tips), parse_mode="Markdown")


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Update {update} caused error: {context.error}")


# ===== MAIN =====
def main():
    init_database()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("drinks", drinks))
    app.add_handler(CommandHandler("suggest", suggest))
    app.add_handler(CommandHandler("mystats", mystats))
    app.add_handler(CommandHandler("setdiabetes", setdiabetes))
    app.add_handler(CommandHandler("achievements", achievements))
    app.add_handler(CommandHandler("emergency", emergency))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("about", about))
    app.add_handler(CommandHandler("water_reminder", water_reminder))
    app.add_handler(CommandHandler("nutrition_tip", nutrition_tip))

    app.add_error_handler(error_handler)

    logger.info("🤖 Diabetes Drinks Bot is running!")
    app.run_polling()


if __name__ == "__main__":

    main()
