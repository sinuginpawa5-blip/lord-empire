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
        conn.commit()# --- ГЛАВНОЕ МЕНЮ И ИГРОВЫЕ ЭКРАНЫ ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = get_user(user.id, user.first_name)
    
    # Если локация не выбрана, предлагаем выбор
    if db_user[2] is None:
        text = (
            f"👑 <b>Добро пожаловать, Лорд {db_user[1]}!</b>\n\n"
            f"Ваш род изгнан, и вам предстоит основать новое поселение.\n"
            f"Где вы заложите свой первый город?\n\n"
            f"🌲 <b>Лес:</b> Много дерева.\n"
            f"⛰️ <b>Горы:</b> Много камня.\n"
            f"🌾 <b>Равнина:</b> Много еды."
        )
        keyboard = [
            [InlineKeyboardButton("🌲 Лес", callback_data="loc_wood")],
            [InlineKeyboardButton("⛰️ Горы", callback_data="loc_stone")],
            [InlineKeyboardButton("🌾 Равнина", callback_data="loc_food")]
        ]
        if update.callback_query:
            await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')
        else:
            await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')
    else:
        await show_main_menu(update, context, user.id)

async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id):
    update_resources(user_id)
    user = get_user(user_id, "")
    
    clan_status = "Нет"
    if user[9] > 0:
        cursor.execute("SELECT name FROM clans WHERE id=?", (user[9],))
        c = cursor.fetchone()
        if c: clan_status = c[0]

    text = (
        f"🏰 <b>Владение Лорда {user[1]}</b>\n"
        f"➖➖➖➖➖➖➖➖➖➖\n"
        f"👥 Население: {user[7]} чел.\n"
        f"🪵 Дерево: {int(user[3])} | 🪨 Камень: {int(user[4])}\n"
        f"🌾 Еда: {int(user[5])} | 💰 Золото: {int(user[6])}\n"
        f"🛡️ Клан: {clan_status}\n"
        f"➖➖➖➖➖➖➖➖➖➖"
    )
    
    keyboard = [
        [InlineKeyboardButton("🏗️ Строительство", callback_data="menu_build")],
        [InlineKeyboardButton("💬 Мировой чат", callback_data="menu_chat"), InlineKeyboardButton("🛡️ Кланы", callback_data="menu_clan")],
        [InlineKeyboardButton("🔄 Обновить", callback_data="menu_main")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode='HTML')
    else:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode='HTML')

# --- ОБРАБОТЧИК КНОПОК ---
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    action = query.data

    # Выбор локации
    if action.startswith("loc_"):
        loc = action.split("_")[1]
        cursor.execute("UPDATE users SET location=? WHERE id=?", (loc, user_id))
        if loc == "wood": cursor.execute("UPDATE users SET wood=wood+1000 WHERE id=?", (user_id,))
        elif loc == "stone": cursor.execute("UPDATE users SET stone=stone+1000 WHERE id=?", (user_id,))
        elif loc == "food": cursor.execute("UPDATE users SET food=food+1000 WHERE id=?", (user_id,))
        conn.commit()
        await show_main_menu(update, context, user_id)
        return

    # Меню строительства
    elif action == "menu_build":
        bld = get_buildings(user_id)
        text = (
            f"🏗️ <b>Строительство</b>\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"🏠 <b>Дома:</b> {bld[0]} шт. (Дают золото)\n"
            f"   <i>Стоимость: 100 🪵, 50 🪨</i>\n\n"
            f"🌾 <b>Фермы:</b> {bld[1]} шт. (Дают еду)\n"
            f"   <i>Стоимость: 150 🪵</i>\n\n"
            f"⛏️ <b>Шахты:</b> {bld[2]} шт. (Дают камень)\n"
            f"   <i>Стоимость: 150 🪵</i>"
        )
        keyboard = [
            [InlineKeyboardButton("🏠 Построить Дом", callback_data="build_house")],
            [InlineKeyboardButton("🌾 Построить Ферму", callback_data="build_farm")],
            [InlineKeyboardButton("⛏️ Построить Шахту", callback_data="build_mine")],
            [InlineKeyboardButton("🔙 Назад", callback_data="menu_main")]
        ]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')

    # Логика покупки зданий
    elif action.startswith("build_"):
        bld_type = action.split("_")[1]
        user = get_user(user_id, "")
        bld = get_buildings(user_id)
        
        success = False
        if bld_type == "house" and user[3] >= 100 and user[4] >= 50:
            cursor.execute("UPDATE users SET wood=wood-100, stone=stone-50, population=population+5 WHERE id=?", (user_id,))
            cursor.execute("UPDATE buildings SET house=house+1 WHERE user_id=?", (user_id,))
            success = True
        elif bld_type == "farm" and user[3] >= 150:
            cursor.execute("UPDATE users SET wood=wood-150 WHERE id=?", (user_id,))
            cursor.execute("UPDATE buildings SET farm=farm+1 WHERE user_id=?", (user_id,))
            success = True
        elif bld_type == "mine" and user[3] >= 150:
            cursor.execute("UPDATE users SET wood=wood-150 WHERE id=?", (user_id,))
            cursor.execute("UPDATE buildings SET mine=mine+1 WHERE user_id=?", (user_id,))
            success = True
            
        if success:
            conn.commit()
            await query.answer("✅ Успешно построено!")
        else:
            await query.answer("❌ Недостаточно ресурсов!", show_alert=True)
        await button_handler(update, context) # Обновляем экран
        return

    # Меню Чата
    elif action == "menu_chat":
        chat_active_users.add(user_id)
        text = (
            f"💬 <b>Мировой чат</b>\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"<i>Напиши любое сообщение, и его увидят все Лорды онлайн!</i>\n"
            f"<i>Чтобы выйти из чата, нажми кнопку ниже.</i>"
        )
        keyboard = [[InlineKeyboardButton("🚪 Выйти из чата", callback_data="chat_exit")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')

    elif action == "chat_exit":
        chat_active_users.discard(user_id)
        await show_main_menu(update, context, user_id)

    # Меню Кланов
    elif action == "menu_clan":
        user = get_user(user_id, "")
        if user[9] > 0:
            cursor.execute("SELECT name FROM clans WHERE id=?", (user[9],))
            c_name = cursor.fetchone()[0]
            text = f"🛡️ Вы состоите в клане <b>{c_name}</b>."
            keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="menu_main")]]
        else:
            text = f"🛡️ <b>Кланы</b>\nВы пока не состоите в клане. Создайте свой или присоединитесь к другому."
            keyboard = [
                [InlineKeyboardButton("➕ Создать клан (500 💰)", callback_data="clan_create")],
                [InlineKeyboardButton("📋 Список кланов", callback_data="clan_list")],
                [InlineKeyboardButton("🔙 Назад", callback_data="menu_main")]
            ]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')
        
    elif action == "clan_create":
        user = get_user(user_id, "")
        if user[6] >= 500:
            cursor.execute("INSERT INTO clans (name, leader_id) VALUES (?, ?)", (f"Клан {user[1]}", user_id))
            clan_id = cursor.lastrowid
            cursor.execute("UPDATE users SET gold=gold-500, clan_id=? WHERE id=?", (clan_id, user_id))
            conn.commit()
            await query.answer("✅ Клан создан!", show_alert=True)
        else:
            await query.answer("❌ Нужно 500 золота!", show_alert=True)
        await button_handler(update, context)
        return
        
    elif action == "clan_list":
        cursor.execute("SELECT name, leader_id FROM clans LIMIT 5")
        clans = cursor.fetchall()
        if not clans:
            text = "Пока нет ни одного клана. Станьте первым!"
        else:
            text = "📋 <b>Топ кланов:</b>\n\n" + "\n".join([f"🛡️ {c[0]} (Лидер ID: {c[1]})" for c in clans])
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="menu_clan")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')

    elif action == "menu_main":
        await show_main_menu(update, context, user_id)

# --- ОБРАБОТЧИК ТЕКСТОВЫХ СООБЩЕНИЙ (ЧАТ) ---
async def handle_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in chat_active_users:
        user = get_user(user_id, update.effective_user.first_name)
        msg_text = f"💬 <b>{user[1]}:</b> {update.message.text}"
        # Рассылаем всем, кто в чате
        for uid in list(chat_active_users):
            if uid != user_id:
                try:
                    await context.bot.send_message(chat_id=uid, text=msg_text, parse_mode='HTML')
                except Exception:
                    pass # Если пользователь заблокировал бота
        # Отправляем копию себе (для подтверждения)
        await update.message.reply_text(msg_text, parse_mode='HTML')

# --- ЗАПУСК БОТА ---
def main():
    # ВСТАВЬ СЮДА СВОЙ ТОКЕН ОТ BOTFATHER
    TOKEN = "9234885623:AAEU3ODaISC69FWT3szbdBXDxuLGNI-jkgl"
    
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_chat))

    print("Сервер империи запущен!")
    app.run_polling()

if __name__ == '__main__':
    main()
