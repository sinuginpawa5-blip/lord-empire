import logging
import time
import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --- ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ ---
conn = sqlite3.connect('empire.db', check_same_thread=False)
cursor = conn.cursor()

cursor.execute('''CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, name TEXT, location TEXT, 
    wood REAL, stone REAL, food REAL, gold REAL, population INTEGER, 
    last_update REAL, clan_id INTEGER DEFAULT 0, chat_mode TEXT DEFAULT 'none'
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS buildings (
    user_id INTEGER, house INTEGER DEFAULT 0, farm INTEGER DEFAULT 0, mine INTEGER DEFAULT 0
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS clans (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, leader_id INTEGER
)''')
conn.commit()

chat_active_users = set()

def get_user(user_id, name):
    cursor.execute("SELECT * FROM users WHERE id=?", (user_id,))
    user = cursor.fetchone()
    if not user:
        cursor.execute("INSERT INTO users (id, name, wood, stone, food, gold, population, last_update) VALUES (?, ?, 500, 500, 500, 100, 10, ?)", 
                       (user_id, name, time.time()))
        cursor.execute("INSERT INTO buildings (user_id) VALUES (?)", (user_id,))
        conn.commit()
        cursor.execute("SELECT * FROM users WHERE id=?", (user_id,))
        user = cursor.fetchone()
    return user

def get_buildings(user_id):
    cursor.execute("SELECT house, farm, mine FROM buildings WHERE user_id=?", (user_id,))
    return cursor.fetchone()

def update_resources(user_id):
    user = get_user(user_id, "")
    bld = get_buildings(user_id)
    now = time.time()
    passed = now - user[8] 
    
    if passed > 10: 
        cycles = passed / 10
        gold_gain = (2 + bld[0] * 10) * cycles
        food_gain = (5 + bld[1] * 5) * cycles
        stone_gain = (5 + bld[2] * 5) * cycles
        
        cursor.execute("UPDATE users SET wood=wood+?, stone=stone+?, food=food+?, gold=gold+?, last_update=? WHERE id=?",
                       (0, stone_gain, food_gain, gold_gain, now, user_id))
        conn.commit()
