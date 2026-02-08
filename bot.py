import os
import logging
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, ConversationHandler, filters
)
from telegram.constants import ParseMode
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from database import Database
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния разговора
(SELECTING_RECIPIENTS, RECORDING_MESSAGE, SELECTING_TIME, 
 SETTING_CITY, VERIFYING_CITY) = range(5)

# Инициализация базы данных
db = Database()

# Временные данные пользователей
user_data_storage = {}

def normalize_city(city: str) -> str:
    """Нормализация названия города для сравнения"""
    return city.lower().strip()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user = update.effective_user
    db.update_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name
    )
    
    # Проверка на ожидающие верификации сообщения (только если бот сам инициировал контакт)
    pending = db.get_pending_verification(user.id)
    if pending and context.user_data.get('verification_initiated'):
        sender_name = f"{pending['sender_first_name']} {pending['sender_last_name'] or ''}".strip()
        await update.message.reply_text(
            f"📬 У вас есть сообщение от {sender_name}!\n\n"
            f"Для подтверждения знакомства, укажите город, откуда родом отправитель.\n"
            f"Введите название города:"
        )
        context.user_data['pending_verification'] = pending
        return VERIFYING_CITY
    
    keyboard = [
        [InlineKeyboardButton("📝 Создать отложенное сообщение", callback_data="create_message")],
        [InlineKeyboardButton("ℹ️ Помощь", callback_data="help")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"Привет, {user.first_name}! 👋\n\n"
        f"Я помогу вам создать отложенное сообщение, которое будет отправлено "
        f"выбранным контактам, если вы не появитесь онлайн в течение указанного времени.\n\n"
        f"Выберите действие:",
        reply_markup=reply_markup
    )
    return ConversationHandler.END

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на кнопки"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "create_message":
        await query.edit_message_text(
            "📋 Шаг 1: Выбор получателей\n\n"
            "Перешлите мне сообщения от пользователей, которым хотите отправить "
            "отложенное сообщение. Можете переслать несколько сообщений.\n\n"
            "Когда закончите, отправьте команду /done"
        )
        context.user_data['recipients'] = []
        return SELECTING_RECIPIENTS
    
    elif query.data == "help":
        await query.edit_message_text(
            "ℹ️ Как пользоваться ботом:\n\n"
            "1️⃣ Выберите получателей (переслав их сообщения)\n"
            "2️⃣ Запишите сообщение (текст, голосовое, видео и т.д.)\n"
            "3️⃣ Укажите период неактивности (от 5 минут до 5 лет)\n"
            "4️⃣ Укажите город для верификации получателей\n\n"
            "Если вы не появитесь онлайн в течение указанного времени, "
            "бот отправит ваше сообщение выбранным контактам.\n\n"
            "Используйте /start для начала работы."
        )
        return ConversationHandler.END
    
    return ConversationHandler.END

async def select_recipients(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик выбора получателей"""
    if update.message.text == "/done":
        if not context.user_data.get('recipients'):
            await update.message.reply_text(
                "❌ Вы не выбрали ни одного получателя. Перешлите хотя бы одно сообщение."
            )
            return SELECTING_RECIPIENTS
        
        recipients_list = "\n".join([
            f"• {r.get('first_name', '')} {r.get('last_name', '')} (@{r.get('username', 'без username')})"
            for r in context.user_data['recipients']
        ])
        
        await update.message.reply_text(
            f"✅ Выбрано получателей: {len(context.user_data['recipients'])}\n\n"
            f"{recipients_list}\n\n"
            f"📝 Шаг 2: Запись сообщения\n\n"
            f"Теперь отправьте сообщение, которое хотите передать получателям.\n"
            f"Это может быть:\n"
            f"• Текст\n"
            f"• Голосовое сообщение\n"
            f"• Видеосообщение (кружок)\n"
            f"• Видео\n"
            f"• Фото\n"
            f"• Документ"
        )
        return RECORDING_MESSAGE
    
    if update.message.forward_from:
        forward_user = update.message.forward_from
        recipient = {
            'id': forward_user.id,
            'username': forward_user.username,
            'first_name': forward_user.first_name,
            'last_name': forward_user.last_name
        }
        
        # Проверка на дубликаты
        if not any(r['id'] == recipient['id'] for r in context.user_data['recipients']):
            context.user_data['recipients'].append(recipient)
            await update.message.reply_text(
                f"✅ Добавлен: {recipient['first_name']} {recipient.get('last_name', '')}\n\n"
                f"Всего получателей: {len(context.user_data['recipients'])}\n\n"
                f"Продолжайте пересылать сообщения или отправьте /done"
            )
        else:
            await update.message.reply_text("⚠️ Этот пользователь уже добавлен.")
    else:
        await update.message.reply_text(
            "⚠️ Пожалуйста, перешлите сообщение от пользователя, "
            "которого хотите добавить в список получателей."
        )
    
    return SELECTING_RECIPIENTS

async def record_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик записи сообщения"""
    message = update.message
    
    # Определение типа сообщения
    if message.text:
        context.user_data['message_type'] = 'text'
        context.user_data['message_content'] = message.text
    elif message.voice:
        context.user_data['message_type'] = 'voice'
        context.user_data['file_id'] = message.voice.file_id
    elif message.video_note:
        context.user_data['message_type'] = 'video_note'
        context.user_data['file_id'] = message.video_note.file_id
    elif message.video:
        context.user_data['message_type'] = 'video'
        context.user_data['file_id'] = message.video.file_id
    elif message.photo:
        context.user_data['message_type'] = 'photo'
        context.user_data['file_id'] = message.photo[-1].file_id
        context.user_data['message_content'] = message.caption
    elif message.document:
        context.user_data['message_type'] = 'document'
        context.user_data['file_id'] = message.document.file_id
        context.user_data['message_content'] = message.caption
    else:
        await message.reply_text("❌ Неподдерживаемый тип сообщения. Попробуйте снова.")
        return RECORDING_MESSAGE
    
    keyboard = [
        [InlineKeyboardButton("5 минут", callback_data="time_5m")],
        [InlineKeyboardButton("1 час", callback_data="time_1h")],
        [InlineKeyboardButton("1 день", callback_data="time_1d")],
        [InlineKeyboardButton("3 дня", callback_data="time_3d")],
        [InlineKeyboardButton("1 неделя", callback_data="time_1w")],
        [InlineKeyboardButton("1 месяц", callback_data="time_1mo")],
        [InlineKeyboardButton("1 год", callback_data="time_1y")],
        [InlineKeyboardButton("Свой период", callback_data="time_custom")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await message.reply_text(
        "✅ Сообщение записано!\n\n"
        "⏱ Шаг 3: Выбор периода неактивности\n\n"
        "Выберите, через какое время неактивности отправить сообщение:",
        reply_markup=reply_markup
    )
    
    return SELECTING_TIME

async def select_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик выбора времени"""
    query = update.callback_query
    await query.answer()
    
    time_map = {
        'time_5m': 5,
        'time_1h': 60,
        'time_1d': 1440,
        'time_3d': 4320,
        'time_1w': 10080,
        'time_1mo': 43200,
        'time_1y': 525600
    }
    
    if query.data == "time_custom":
        await query.edit_message_text(
            "⏱ Укажите свой период неактивности\n\n"
            "Отправьте число минут (от 5 до 2628000 - это 5 лет)\n"
            "Например: 120 (для 2 часов)"
        )
        context.user_data['awaiting_custom_time'] = True
        return SELECTING_TIME
    
    minutes = time_map.get(query.data)
    if minutes:
        context.user_data['inactive_period'] = minutes
        await query.edit_message_text(
            f"✅ Период неактивности установлен: {format_time(minutes)}\n\n"
            f"🏙 Шаг 4: Верификация\n\n"
            f"Укажите город, откуда вы родом. Получателям нужно будет "
            f"указать этот город для подтверждения знакомства с вами.\n\n"
            f"Введите название города:"
        )
        return SETTING_CITY
    
    return SELECTING_TIME

async def handle_custom_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик пользовательского времени"""
    if context.user_data.get('awaiting_custom_time'):
        try:
            minutes = int(update.message.text)
            if minutes < 5 or minutes > 2628000:
                await update.message.reply_text(
                    "❌ Период должен быть от 5 минут до 2628000 минут (5 лет).\n"
                    "Попробуйте снова:"
                )
                return SELECTING_TIME
            
            context.user_data['inactive_period'] = minutes
            context.user_data['awaiting_custom_time'] = False
            
            await update.message.reply_text(
                f"✅ Период неактивности установлен: {format_time(minutes)}\n\n"
                f"🏙 Шаг 4: Верификация\n\n"
                f"Укажите город, откуда вы родом. Получателям нужно будет "
                f"указать этот город для подтверждения знакомства с вами.\n\n"
                f"Введите название города:"
            )
            return SETTING_CITY
        except ValueError:
            await update.message.reply_text(
                "❌ Пожалуйста, введите число. Попробуйте снова:"
            )
            return SELECTING_TIME
    
    return SELECTING_TIME

def format_time(minutes: int) -> str:
    """Форматирование времени для отображения"""
    if minutes < 60:
        return f"{minutes} мин."
    elif minutes < 1440:
        hours = minutes // 60
        return f"{hours} ч."
    elif minutes < 10080:
        days = minutes // 1440
        return f"{days} дн."
    elif minutes < 43200:
        weeks = minutes // 10080
        return f"{weeks} нед."
    elif minutes < 525600:
        months = minutes // 43200
        return f"{months} мес."
    else:
        years = minutes // 525600
        return f"{years} г."

async def set_city(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик установки города"""
    city = update.message.text.strip()
    
    if len(city) < 2:
        await update.message.reply_text(
            "❌ Название города слишком короткое. Попробуйте снова:"
        )
        return SETTING_CITY
    
    context.user_data['city'] = city
    
    # Сохранение города пользователя
    user = update.effective_user
    db.update_user(user_id=user.id, city=city)
    
    # Создание записи в базе данных
    message_id = db.create_message(
        sender_id=user.id,
        city_verification=city,
        inactive_period=context.user_data['inactive_period'],
        message_type=context.user_data['message_type'],
        message_content=context.user_data.get('message_content'),
        file_id=context.user_data.get('file_id')
    )
    
    # Добавление получателей
    db.add_recipients(message_id, context.user_data['recipients'])
    
    recipients_count = len(context.user_data['recipients'])
    
    await update.message.reply_text(
        f"✅ Отложенное сообщение создано!\n\n"
        f"📊 Параметры:\n"
        f"• Получателей: {recipients_count}\n"
        f"• Период неактивности: {format_time(context.user_data['inactive_period'])}\n"
        f"• Город для верификации: {city}\n\n"
        f"Если вы не появитесь онлайн в течение указанного времени, "
        f"бот автоматически отправит ваше сообщение получателям.\n\n"
        f"Используйте /start для создания нового сообщения."
    )
    
    # Очистка данных пользователя
    context.user_data.clear()
    
    return ConversationHandler.END

async def verify_city(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик верификации города"""
    user_city = update.message.text.strip()
    pending = context.user_data.get('pending_verification')
    
    if not pending:
        await update.message.reply_text(
            "❌ Нет ожидающих верификации сообщений.\n"
            "Используйте /start"
        )
        return ConversationHandler.END
    
    correct_city = pending['city_verification']
    
    if normalize_city(user_city) == normalize_city(correct_city):
        # Верификация успешна
        db.mark_recipient_verified(update.effective_user.id, pending['message_id'])
        
        # Получение сообщения из базы
        messages = db.get_pending_messages()
        message_data = next((m for m in messages if m['id'] == pending['message_id']), None)
        
        if message_data:
            sender_name = f"{message_data['sender_first_name']} {message_data['sender_last_name'] or ''}".strip()
            
            await update.message.reply_text(
                f"✅ Верификация успешна!\n\n"
                f"📬 Сообщение от {sender_name}:"
            )
            
            # Отправка сообщения
            await send_stored_message(update, context, message_data)
            
            # Отметка о доставке
            db.mark_recipient_delivered(update.effective_user.id, pending['message_id'])
            
            # Проверка, все ли получатели получили сообщение
            remaining = db.get_message_recipients(pending['message_id'])
            if not remaining:
                db.mark_message_sent(pending['message_id'])
        
        context.user_data.clear()
        return ConversationHandler.END
    else:
        await update.message.reply_text(
            f"❌ Неверный город. Попробуйте снова:\n\n"
            f"Подсказка: город, откуда родом отправитель"
        )
        return VERIFYING_CITY

async def handle_verification_outside_conversation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик верификации вне ConversationHandler"""
    user_id = update.effective_user.id
    user_city = update.message.text.strip()
    
    # Проверяем, есть ли ожидающие верификации сообщения
    pending = db.get_pending_verification(user_id)
    
    if not pending:
        return  # Это обычное сообщение, не верификация
    
    correct_city = pending['city_verification']
    
    if normalize_city(user_city) == normalize_city(correct_city):
        # Верификация успешна
        db.mark_recipient_verified(user_id, pending['message_id'])
        
        # Получение сообщения из базы
        messages = db.get_pending_messages()
        message_data = next((m for m in messages if m['id'] == pending['message_id']), None)
        
        if message_data:
            sender_name = f"{message_data['sender_first_name']} {message_data['sender_last_name'] or ''}".strip()
            
            await update.message.reply_text(
                f"✅ Верификация успешна!\n\n"
                f"📬 Сообщение от {sender_name}:"
            )
            
            # Отправка сообщения
            await send_stored_message(update, context, message_data)
            
            # Отметка о доставке
            db.mark_recipient_delivered(user_id, pending['message_id'])
            
            # Проверка, все ли получатели получили сообщение
            remaining = db.get_message_recipients(pending['message_id'])
            if not remaining:
                db.mark_message_sent(pending['message_id'])
    else:
        await update.message.reply_text(
            f"❌ Неверный город. Попробуйте снова:\n\n"
            f"Подсказка: город, откуда родом отправитель"
        )

async def send_stored_message(update: Update, context: ContextTypes.DEFAULT_TYPE, message_data: dict):
    """Отправка сохраненного сообщения"""
    chat_id = update.effective_chat.id
    msg_type = message_data['message_type']
    
    try:
        if msg_type == 'text':
            await context.bot.send_message(chat_id=chat_id, text=message_data['message_content'])
        elif msg_type == 'voice':
            await context.bot.send_voice(chat_id=chat_id, voice=message_data['file_id'])
        elif msg_type == 'video_note':
            await context.bot.send_video_note(chat_id=chat_id, video_note=message_data['file_id'])
        elif msg_type == 'video':
            await context.bot.send_video(
                chat_id=chat_id, 
                video=message_data['file_id'],
                caption=message_data.get('message_content')
            )
        elif msg_type == 'photo':
            await context.bot.send_photo(
                chat_id=chat_id,
                photo=message_data['file_id'],
                caption=message_data.get('message_content')
            )
        elif msg_type == 'document':
            await context.bot.send_document(
                chat_id=chat_id,
                document=message_data['file_id'],
                caption=message_data.get('message_content')
            )
    except Exception as e:
        logger.error(f"Ошибка отправки сообщения: {e}")
        await context.bot.send_message(
            chat_id=chat_id,
            text="❌ Произошла ошибка при отправке сообщения."
        )

async def check_inactive_users(context: ContextTypes.DEFAULT_TYPE):
    """Проверка неактивных пользователей и отправка сообщений"""
    logger.info("Проверка неактивных пользователей...")
    
    pending_messages = db.get_pending_messages()
    
    for message in pending_messages:
        last_seen = datetime.fromisoformat(message['last_seen'])
        inactive_period = timedelta(minutes=message['inactive_period'])
        
        if datetime.now() - last_seen >= inactive_period:
            # Пользователь неактивен достаточно долго
            recipients = db.get_message_recipients(message['id'])
            sender_name = f"{message['sender_first_name']} {message['sender_last_name'] or ''}".strip()
            
            for recipient in recipients:
                try:
                    # Отправка запроса на верификацию получателю
                    await context.bot.send_message(
                        chat_id=recipient['recipient_id'],
                        text=f"📬 У вас есть сообщение от {sender_name}!\n\n"
                             f"Для подтверждения знакомства, укажите город, откуда родом отправитель.\n\n"
                             f"Введите название города:"
                    )
                    logger.info(f"Запрос верификации отправлен пользователю {recipient['recipient_id']}")
                    
                    # Сохраняем информацию о том, что верификация инициирована
                    # Это будет использоваться в обработчике текстовых сообщений
                    
                except Exception as e:
                    logger.error(f"Ошибка отправки запроса верификации: {e}")

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена текущей операции"""
    context.user_data.clear()
    await update.message.reply_text(
        "❌ Операция отменена.\n\n"
        "Используйте /start для начала работы."
    )
    return ConversationHandler.END

def main():
    """Запуск бота"""
    token = os.getenv('BOT_TOKEN')
    
    if not token:
        logger.error("BOT_TOKEN не найден в переменных окружения!")
        return
    
    # Запуск веб-сервера для поддержания активности (для Replit/Glitch)
    try:
        from keep_alive import keep_alive
        keep_alive()
        logger.info("Веб-сервер для поддержания активности запущен")
    except ImportError:
        logger.info("keep_alive.py не найден, пропускаем веб-сервер")
    
    # Создание приложения
    application = Application.builder().token(token).build()
    
    # Настройка планировщика для проверки неактивных пользователей
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        check_inactive_users,
        'interval',
        minutes=5,
        args=[application]
    )
    scheduler.start()
    
    # Обработчик разговора
    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('start', start),
            CallbackQueryHandler(button_handler)
        ],
        states={
            SELECTING_RECIPIENTS: [
                MessageHandler(filters.ALL, select_recipients)
            ],
            RECORDING_MESSAGE: [
                MessageHandler(filters.ALL & ~filters.COMMAND, record_message)
            ],
            SELECTING_TIME: [
                CallbackQueryHandler(select_time),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_custom_time)
            ],
            SETTING_CITY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, set_city)
            ],
            VERIFYING_CITY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, verify_city)
            ]
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )
    
    application.add_handler(conv_handler)
    
    # Обработчик верификации вне ConversationHandler (когда бот сам инициирует контакт)
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        handle_verification_outside_conversation
    ))
    
    # Запуск бота
    logger.info("Бот запущен!")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
