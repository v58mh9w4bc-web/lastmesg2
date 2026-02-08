"""
Модуль для поддержания активности бота на Replit/Glitch
Создает простой веб-сервер, который можно пинговать
"""

from flask import Flask
from threading import Thread

app = Flask('')

@app.route('/')
def home():
    return "✅ Bot is alive and running!"

@app.route('/status')
def status():
    return {
        "status": "online",
        "message": "Telegram bot is running"
    }

def run():
    """Запуск Flask сервера"""
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    """Запуск сервера в отдельном потоке"""
    t = Thread(target=run)
    t.daemon = True
    t.start()
