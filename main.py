import logging
import sqlite3
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, ConversationHandler, filters


BOT_TOKEN = "YOUR_BOT_TOKEN"



# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния для ConversationHandler
TYPE, NAME, DESCRIPTION, PRICE, FILTER_TYPE, FILTER_PRICE_MIN, FILTER_PRICE_MAX, REVIEW = range(8)

# Инициализация базы данных
def init_db():
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()

    # Таблица пользователей
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        last_name TEXT,
        phone_number TEXT
    )
    ''')

    # Таблица оборудования
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS equipment (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER,
        type TEXT,
        name TEXT,
        description TEXT,
        price_per_day REAL,
        is_active BOOLEAN DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (owner_id) REFERENCES users (id)
    )
    ''')

    # Таблица избранного
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS favorites (
        user_id INTEGER,
        equipment_id INTEGER,
        PRIMARY KEY (user_id, equipment_id),
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (equipment_id) REFERENCES equipment (id)
    )
    ''')

    # Таблица аренд (сделок)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS rentals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        equipment_id INTEGER,
        renter_id INTEGER,
        owner_id INTEGER,
        start_date TIMESTAMP,
        end_date TIMESTAMP,
        status TEXT DEFAULT 'completed',
        review_text TEXT,
        review_rating INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (equipment_id) REFERENCES equipment (id),
        FOREIGN KEY (renter_id) REFERENCES users (id),
        FOREIGN KEY (owner_id) REFERENCES users (id)
    )
    ''')

    # Таблица запросов контактов
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS contact_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        equipment_id INTEGER,
        renter_id INTEGER,
        requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (equipment_id) REFERENCES equipment (id),
        FOREIGN KEY (renter_id) REFERENCES users (id)
    )
    ''')

    conn.commit()
    conn.close()

# Добавление тестовых данных
def add_test_data():
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()

    # Добавляем тестовых пользователей
    test_users = [
        (1001, 'cinema_pro', 'Алексей', 'Иванов', '+79161234567'),
        (1002, 'film_master', 'Мария', 'Петрова', '+79167654321'),
        (1003, 'video_artist', 'Дмитрий', 'Сидоров', '+79169998877'),
        (1004, 'camera_rent', 'Екатерина', 'Смирнова', '+79165554433')
    ]

    cursor.executemany('''
    INSERT OR IGNORE INTO users (id, username, first_name, last_name, phone_number)
    VALUES (?, ?, ?, ?, ?)
    ''', test_users)

    # Добавляем тестовое оборудование
    test_equipment = [
        (1001, 'Камера', 'Sony FX6', 'Профессиональная кинокамера с полным кадром. Отличное состояние, полный комплект.', 5000.0, 1),
        (1001, 'Объектив', 'Canon 24-70mm f/2.8', 'Универсальный зум-объектив. Резкий, быстрый автофокус.', 1500.0, 1),
        (1002, 'Камера', 'Blackmagic URSA Mini Pro', '4.6K кинокамера с сенсором Super 35. Идеальна для съемки фильмов.', 4500.0, 1),
        (1002, 'Свет', 'Aputure 300D', 'Светодиодный светильник с высокой мощностью. Комплект с софтбоксом.', 2000.0, 1),
        (1003, 'Микрофон', 'Rode NTG3', 'Направленный конденсаторный микрофон. Отлично подходит для записи диалогов.', 800.0, 1),
        (1003, 'Стабилизатор', 'DJI Ronin-S', '3-осевой стабилизатор для камер. Плавные движения, долгая работа.', 1200.0, 1),
        (1004, 'Камера', 'Canon C200', 'Кинокамера с RAW записью. Автофокус с Dual Pixel.', 4000.0, 1),
        (1004, 'Объектив', 'Sigma 18-35mm f/1.8', 'Сверхсветосильный зум-объектив. Отличная резкость.', 1000.0, 1)
    ]

    cursor.executemany('''
    INSERT OR IGNORE INTO equipment (owner_id, type, name, description, price_per_day, is_active)
    VALUES (?, ?, ?, ?, ?, ?)
    ''', test_equipment)

    conn.commit()
    conn.close()

    print("Тестовые данные успешно добавлены!")

# Функция для получения пользователя
def get_user(user_id):
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

# Функция для добавления пользователя
def add_user(user_id, username, first_name, last_name):
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()
    cursor.execute('''
    INSERT OR IGNORE INTO users (id, username, first_name, last_name)
    VALUES (?, ?, ?, ?)
    ''', (user_id, username, first_name, last_name))
    conn.commit()
    conn.close()

# Главное меню
async def main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    add_user(user.id, user.username, user.first_name, user.last_name)

    keyboard = [
        ['Взять в аренду', 'Сдать в аренду'],
        ['Моё оборудование', 'Избранное'],
        ['Мои аренды']
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    if update.callback_query:
        await update.callback_query.message.reply_text(
            'Главное меню:',
            reply_markup=reply_markup
        )
    else:
        await update.message.reply_text(
            'Главное меню:',
            reply_markup=reply_markup
        )

# Обработка текстовых сообщений
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    if text == 'Взять в аренду':
        context.user_data['filters'] = {}  # Сброс фильтров
        await show_equipment(update, context)
    elif text == 'Сдать в аренду':
        await start_rent_out(update, context)
    elif text == 'Моё оборудование':
        await show_my_equipment(update, context)
    elif text == 'Избранное':
        await show_favorites(update, context)
    elif text == 'Мои аренды':
        await show_my_rentals(update, context)
    elif text == 'Главное меню':
        await main_menu(update, context)
    else:
        await update.message.reply_text('Пожалуйста, используйте кнопки меню.')

# Показать оборудование для аренды с фильтрами
async def show_equipment(update: Update, context: ContextTypes.DEFAULT_TYPE, offset=0):
    user_id = update.effective_user.id
    filters = context.user_data.get('filters', {})

    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()

    # Базовый запрос
    query = '''
    SELECT * FROM equipment
    WHERE is_active = 1 AND owner_id != ?
    '''
    params = [user_id]

    # Добавляем фильтры
    if filters.get('type'):
        query += ' AND type = ?'
        params.append(filters['type'])

    if filters.get('min_price') is not None:
        query += ' AND price_per_day >= ?'
        params.append(filters['min_price'])

    if filters.get('max_price') is not None:
        query += ' AND price_per_day <= ?'
        params.append(filters['max_price'])

    query += ' ORDER BY created_at DESC LIMIT 1 OFFSET ?'
    params.append(offset)

    cursor.execute(query, params)
    equipment = cursor.fetchone()

    # Получаем общее количество
    count_query = '''
    SELECT COUNT(*) FROM equipment
    WHERE is_active = 1 AND owner_id != ?
    '''
    count_params = [user_id]

    if filters.get('type'):
        count_query += ' AND type = ?'
        count_params.append(filters['type'])

    if filters.get('min_price') is not None:
        count_query += ' AND price_per_day >= ?'
        count_params.append(filters['min_price'])

    if filters.get('max_price') is not None:
        count_query += ' AND price_per_day <= ?'
        count_params.append(filters['max_price'])

    cursor.execute(count_query, count_params)
    total_count = cursor.fetchone()[0]

    conn.close()

    if equipment:
        context.user_data['current_equipment'] = equipment
        context.user_data['current_offset'] = offset
        context.user_data['total_count'] = total_count

        equipment_id, owner_id, eq_type, name, description, price, is_active, created_at = equipment

        message = f"""
📹 *{name}*
🔧 Тип: {eq_type}
💰 Цена: {price} руб./день
📝 Описание: {description}
        """

        keyboard = []

        # Кнопки навигации
        nav_buttons = []
        if offset > 0:
            nav_buttons.append(InlineKeyboardButton("⬅️ Предыдущее", callback_data=f"prev_{offset-1}"))

        if offset < total_count - 1:
            nav_buttons.append(InlineKeyboardButton("Следующее ➡️", callback_data=f"next_{offset+1}"))

        if nav_buttons:
            keyboard.append(nav_buttons)

        # Основные кнопки
        keyboard.extend([
            [InlineKeyboardButton("🔍 Фильтры", callback_data="filters")],
            [
                InlineKeyboardButton("❤️ Добавить в избранное", callback_data=f"fav_{equipment_id}"),
                InlineKeyboardButton("📞 Получить контакт", callback_data=f"contact_{equipment_id}")
            ],
            [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
        ])

        reply_markup = InlineKeyboardMarkup(keyboard)

        if update.callback_query:
            await update.callback_query.edit_message_text(
                message,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                message,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
    else:
        message = "❌ Нет оборудования, соответствующего вашим фильтрам."
        keyboard = [
            [InlineKeyboardButton("🔍 Изменить фильтры", callback_data="filters")],
            [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        if update.callback_query:
            await update.callback_query.edit_message_text(message, reply_markup=reply_markup)
        else:
            await update.message.reply_text(message, reply_markup=reply_markup)

# Обработка callback queries
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data
    user_id = query.from_user.id

    if data == 'main_menu':
        await main_menu(update, context)
    elif data.startswith('next_'):
        offset = int(data.split('_')[1])
        await show_equipment_query(query, context, offset)
    elif data.startswith('prev_'):
        offset = int(data.split('_')[1])
        await show_equipment_query(query, context, offset)
    elif data == 'filters':
        await show_filters_menu(query, context)
    elif data.startswith('set_filter_'):
        filter_type = data.split('_')[2]
        if filter_type == 'type':
            await choose_equipment_type(query, context)
        elif filter_type == 'price':
            await set_min_price(query, context)
        elif filter_type == 'clear':
            context.user_data['filters'] = {}
            await query.answer('Фильтры очищены!')
            await show_equipment_query(query, context, 0)
    elif data.startswith('filter_type_'):
        eq_type = data.split('_')[2]
        context.user_data.setdefault('filters', {})['type'] = eq_type
        await query.answer(f'Тип установлен: {eq_type}')
        await show_equipment_query(query, context, 0)
    elif data.startswith('fav_'):
        equipment_id = int(data.split('_')[1])
        await add_to_favorites(query, context, equipment_id)
    elif data.startswith('contact_'):
        equipment_id = int(data.split('_')[1])
        await get_contact(query, context, equipment_id)
    elif data.startswith('toggle_'):
        equipment_id = int(data.split('_')[1])
        await toggle_equipment(query, context, equipment_id)
    elif data.startswith('review_'):
        rental_id = int(data.split('_')[1])
        await start_review(query, context, rental_id)

async def show_equipment_query(query, context, offset):
    if offset < 0:
        offset = 0

    user_id = query.from_user.id
    filters = context.user_data.get('filters', {})

    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()

    query_sql = '''
    SELECT * FROM equipment
    WHERE is_active = 1 AND owner_id != ?
    '''
    params = [user_id]

    if filters.get('type'):
        query_sql += ' AND type = ?'
        params.append(filters['type'])

    if filters.get('min_price') is not None:
        query_sql += ' AND price_per_day >= ?'
        params.append(filters['min_price'])

    if filters.get('max_price') is not None:
        query_sql += ' AND price_per_day <= ?'
        params.append(filters['max_price'])

    query_sql += ' ORDER BY created_at DESC LIMIT 1 OFFSET ?'
    params.append(offset)

    cursor.execute(query_sql, params)
    equipment = cursor.fetchone()

    # Получаем общее количество
    count_query = '''
    SELECT COUNT(*) FROM equipment
    WHERE is_active = 1 AND owner_id != ?
    '''
    count_params = [user_id]

    if filters.get('type'):
        count_query += ' AND type = ?'
        count_params.append(filters['type'])

    if filters.get('min_price') is not None:
        count_query += ' AND price_per_day >= ?'
        count_params.append(filters['min_price'])

    if filters.get('max_price') is not None:
        count_query += ' AND price_per_day <= ?'
        count_params.append(filters['max_price'])

    cursor.execute(count_query, count_params)
    total_count = cursor.fetchone()[0]

    conn.close()

    if equipment:
        equipment_id, owner_id, eq_type, name, description, price, is_active, created_at = equipment

        message = f"""
📹 *{name}*
🔧 Тип: {eq_type}
💰 Цена: {price} руб./день
📝 Описание: {description}
        """

        keyboard = []

        # Кнопки навигации
        nav_buttons = []
        if offset > 0:
            nav_buttons.append(InlineKeyboardButton("⬅️ Предыдущее", callback_data=f"prev_{offset-1}"))

        if offset < total_count - 1:
            nav_buttons.append(InlineKeyboardButton("Следующее ➡️", callback_data=f"next_{offset+1}"))

        if nav_buttons:
            keyboard.append(nav_buttons)

        keyboard.extend([
            [InlineKeyboardButton("🔍 Фильтры", callback_data="filters")],
            [
                InlineKeyboardButton("❤️ Добавить в избранное", callback_data=f"fav_{equipment_id}"),
                InlineKeyboardButton("📞 Получить контакт", callback_data=f"contact_{equipment_id}")
            ],
            [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
        ])

        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            message,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    else:
        message = "❌ Нет оборудования, соответствующего вашим фильтрам."
        keyboard = [
            [InlineKeyboardButton("🔍 Изменить фильтры", callback_data="filters")],
            [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(message, reply_markup=reply_markup)

async def show_filters_menu(query, context):
    filters = context.user_data.get('filters', {})

    message = "🔍 *Фильтры поиска:*\n\n"

    if filters.get('type'):
        message += f"• Тип: {filters['type']}\n"
    else:
        message += "• Тип: Все\n"

    if filters.get('min_price') is not None:
        message += f"• Мин. цена: {filters['min_price']} руб.\n"
    else:
        message += "• Мин. цена: Не установлено\n"

    if filters.get('max_price') is not None:
        message += f"• Макс. цена: {filters['max_price']} руб.\n"
    else:
        message += "• Макс. цена: Не установлено\n"

    keyboard = [
        [InlineKeyboardButton("📁 Выбрать тип", callback_data="set_filter_type")],
        [InlineKeyboardButton("💰 Установить цену", callback_data="set_filter_price")],
        [InlineKeyboardButton("🗑️ Очистить фильтры", callback_data="set_filter_clear")],
        [InlineKeyboardButton("🔙 Назад к поиску", callback_data=f"next_{context.user_data.get('current_offset', 0)}")]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        message,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def choose_equipment_type(query, context):
    keyboard = [
        [InlineKeyboardButton("📹 Камера", callback_data="filter_type_Камера")],
        [InlineKeyboardButton("🔍 Объектив", callback_data="filter_type_Объектив")],
        [InlineKeyboardButton("🎤 Микрофон", callback_data="filter_type_Микрофон")],
        [InlineKeyboardButton("💡 Свет", callback_data="filter_type_Свет")],
        [InlineKeyboardButton("📊 Стабилизатор", callback_data="filter_type_Стабилизатор")],
        [InlineKeyboardButton("❌ Без типа", callback_data="filter_type_")],
        [InlineKeyboardButton("🔙 Назад", callback_data="filters")]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "Выберите тип оборудования:",
        reply_markup=reply_markup
    )

async def set_min_price(query, context):
    await query.edit_message_text(
        "Введите минимальную цену (руб.):\n\nИли отправьте 0 чтобы сбросить",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="filters")]])
    )
    return FILTER_PRICE_MIN

async def get_min_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        min_price = float(update.message.text)
        if min_price == 0:
            context.user_data.setdefault('filters', {}).pop('min_price', None)
        else:
            context.user_data.setdefault('filters', {})['min_price'] = min_price

        await update.message.reply_text(
            "Теперь введите максимальную цену (руб.):\n\nИли отправьте 0 чтобы сбросить",
            reply_markup=ReplyKeyboardRemove()
        )
        return FILTER_PRICE_MAX
    except ValueError:
        await update.message.reply_text("Пожалуйста, введите число:")
        return FILTER_PRICE_MIN

async def get_max_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        max_price = float(update.message.text)
        if max_price == 0:
            context.user_data.setdefault('filters', {}).pop('max_price', None)
        else:
            context.user_data.setdefault('filters', {})['max_price'] = max_price

        await update.message.reply_text("Фильтры цены установлены!")
        await show_equipment(update, context, 0)
        return ConversationHandler.END
    except ValueError:
        await update.message.reply_text("Пожалуйста, введите число:")
        return FILTER_PRICE_MAX

async def add_to_favorites(query, context, equipment_id):
    user_id = query.from_user.id
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()

    try:
        cursor.execute('INSERT INTO favorites (user_id, equipment_id) VALUES (?, ?)', (user_id, equipment_id))
        conn.commit()
        await query.answer('Добавлено в избранное! ❤️')
    except sqlite3.IntegrityError:
        await query.answer('Уже в избранном!')
    finally:
        conn.close()

async def get_contact(query, context, equipment_id):
    user_id = query.from_user.id
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()

    # Получаем информацию о владельце
    cursor.execute('SELECT owner_id FROM equipment WHERE id = ?', (equipment_id,))
    result = cursor.fetchone()
    if not result:
        await query.answer('Оборудование не найдено!')
        return

    owner_id = result[0]

    cursor.execute('SELECT * FROM users WHERE id = ?', (owner_id,))
    owner = cursor.fetchone()

    if owner:
        # Создаем запись о сделке (аренде)
        cursor.execute('''
        INSERT INTO rentals (equipment_id, renter_id, owner_id, start_date, status)
        VALUES (?, ?, ?, datetime('now'), 'completed')
        ''', (equipment_id, user_id, owner_id))

        # Записываем запрос контакта
        cursor.execute('INSERT INTO contact_requests (equipment_id, renter_id) VALUES (?, ?)',
                      (equipment_id, user_id))

        conn.commit()

        owner_id, username, first_name, last_name, phone = owner
        contact_info = f"""
✅ *Сделка совершена!*
📞 Контакт владельца:
👤 Имя: {first_name} {last_name}
📧 Username: @{username}
        """

        if phone:
            contact_info += f"\n📱 Телефон: {phone}"

        await query.message.reply_text(contact_info, parse_mode='Markdown')
    else:
        await query.answer('Контактная информация не найдена.')

    conn.close()

# Сдать в аренду - начало процесса
async def start_rent_out(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        'Выберите тип оборудования:',
        reply_markup=ReplyKeyboardMarkup([
            ['Камера', 'Объектив'],
            ['Микрофон', 'Свет'],
            ['Стабилизатор', 'Другое']
        ], resize_keyboard=True)
    )
    return TYPE

async def get_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['type'] = update.message.text
    await update.message.reply_text(
        'Введите название оборудования:',
        reply_markup=ReplyKeyboardRemove()
    )
    return NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['name'] = update.message.text
    await update.message.reply_text('Введите описание оборудования:')
    return DESCRIPTION

async def get_description(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['description'] = update.message.text
    await update.message.reply_text('Введите цену за день аренды (руб.):')
    return PRICE

async def get_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        price = float(update.message.text)
        context.user_data['price'] = price

        # Сохраняем оборудование в базу
        conn = sqlite3.connect('equipment_rental.db')
        cursor = conn.cursor()
        cursor.execute('''
        INSERT INTO equipment (owner_id, type, name, description, price_per_day)
        VALUES (?, ?, ?, ?, ?)
        ''', (
            update.effective_user.id,
            context.user_data['type'],
            context.user_data['name'],
            context.user_data['description'],
            context.user_data['price']
        ))
        conn.commit()
        conn.close()

        await update.message.reply_text(
            'Оборудование успешно добавлено!',
            reply_markup=ReplyKeyboardMarkup([['Главное меню']], resize_keyboard=True)
        )
        return ConversationHandler.END
    except ValueError:
        await update.message.reply_text('Пожалуйста, введите корректную цену:')
        return PRICE

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        'Отменено.',
        reply_markup=ReplyKeyboardMarkup([['Главное меню']], resize_keyboard=True)
    )
    return ConversationHandler.END

# Показать моё оборудование
async def show_my_equipment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM equipment WHERE owner_id = ?', (user_id,))
    equipment_list = cursor.fetchall()
    conn.close()

    if equipment_list:
        for equipment in equipment_list:
            equipment_id, owner_id, eq_type, name, description, price, is_active, created_at = equipment

            status = "✅ Активно" if is_active else "❌ Неактивно"

            message = f"""
📹 *{name}*
🔧 Тип: {eq_type}
💰 Цена: {price} руб./день
📝 Описание: {description}
📊 Статус: {status}
            """

            keyboard = [
                [
                    InlineKeyboardButton("❌ Выключить" if is_active else "✅ Включить",
                                      callback_data=f"toggle_{equipment_id}")
                ]
            ]

            reply_markup = InlineKeyboardMarkup(keyboard)

            await update.message.reply_text(
                message,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
    else:
        await update.message.reply_text('У вас нет оборудования для аренды.')

async def toggle_equipment(query, context, equipment_id):
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()

    # Получаем текущий статус
    cursor.execute('SELECT is_active FROM equipment WHERE id = ?', (equipment_id,))
    current_status = cursor.fetchone()[0]

    # Меняем статус
    new_status = not current_status
    cursor.execute('UPDATE equipment SET is_active = ? WHERE id = ?', (new_status, equipment_id))
    conn.commit()
    conn.close()

    status_text = "выключено" if new_status else "включено"
    await query.answer(f"Оборудование {status_text}")
    await query.message.edit_reply_markup(
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Включить" if not new_status else "❌ Выключить",
                              callback_data=f"toggle_{equipment_id}")
        ]])
    )

# Показать избранное
async def show_favorites(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()
    cursor.execute('''
    SELECT e.* FROM equipment e
    JOIN favorites f ON e.id = f.equipment_id
    WHERE f.user_id = ? AND e.is_active = 1
    ''', (user_id,))

    favorites = cursor.fetchall()
    conn.close()

    if favorites:
        for equipment in favorites:
            equipment_id, owner_id, eq_type, name, description, price, is_active, created_at = equipment

            message = f"""
❤️ *{name}*
🔧 Тип: {eq_type}
💰 Цена: {price} руб./день
📝 Описание: {description}
            """

            keyboard = [
                [
                    InlineKeyboardButton("📞 Получить контакт", callback_data=f"contact_{equipment_id}")
                ]
            ]

            reply_markup = InlineKeyboardMarkup(keyboard)

            await update.message.reply_text(
                message,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
    else:
        await update.message.reply_text('У вас нет избранных объявлений.')

# Показать мои аренды
async def show_my_rentals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect('equipment_rental.db')
    cursor = conn.cursor()

    # Получаем аренды где пользователь был арендатором
    cursor.execute('''
    SELECT r.*, e.name, u.first_name, u.last_name
    FROM rentals r
    JOIN equipment e ON r.equipment_id = e.id
    JOIN users u ON r.owner_id = u.id
    WHERE r.renter_id = ?
    ''', (user_id,))

    rentals = cursor.fetchall()
    conn.close()

    if rentals:
        for rental in rentals:
            rental_id, equipment_id, renter_id, owner_id, start_date, end_date, status, review_text, review_rating, created_at, eq_name, owner_first, owner_last = rental

            status_emoji = "✅" if status == 'completed' else "⏳" if status == 'active' else "❌"

            message = f"""
📦 *Аренда: {eq_name}*
👤 Владелец: {owner_first} {owner_last}
📊 Статус: {status_emoji} {status}
            """

            keyboard = []
            if status == 'completed' and not review_text:
                keyboard.append([
                    InlineKeyboardButton("💬 Оставить отзыв", callback_data=f"review_{rental_id}")
                ])

            reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None

            await update.message.reply_text(
                message,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
    else:
        await update.message.reply_text('У вас нет активных аренд.')

# Основная функция
def main():
    # Инициализация базы данных
    # init_db()

    # Добавление тестовых данных при первом запуске
    # add_test_data()

    # Создание приложения
    application = Application.builder().token(BOT_TOKEN).build()

    # Добавление обработчиков
    application.add_handler(CommandHandler("start", main_menu))

    # ConversationHandler для сдачи в аренду
    rent_conv_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex('^Сдать в аренду$'), start_rent_out)],
        states={
            TYPE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_type)],
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_description)],
            PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_price)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )

    # ConversationHandler для фильтров цены
    filter_conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(set_min_price, pattern='^set_filter_price$')],
        states={
            FILTER_PRICE_MIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_min_price)],
            FILTER_PRICE_MAX: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_max_price)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )

    application.add_handler(rent_conv_handler)
    application.add_handler(filter_conv_handler)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(button_handler))

    # Запуск бота
    application.run_polling()

if __name__ == '__main__':
    main()