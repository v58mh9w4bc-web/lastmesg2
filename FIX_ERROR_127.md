# 🔧 Исправление ошибки "Exited with status 127"

## ❌ Проблема

Вы получили ошибку:
```
Exited with status 127 while running your code
```

## 🎯 Причина

Вы создали **Web Service** вместо **Background Worker**. Telegram боты должны работать как фоновые процессы, а не веб-сервисы.

## ✅ Решение

### Вариант 1: Создать заново (РЕКОМЕНДУЕТСЯ)

1. **Удалите текущий сервис:**
   - Зайдите в Dashboard на Render.com
   - Откройте ваш сервис
   - Settings → Delete Service

2. **Создайте Background Worker:**
   - Нажмите "New +" 
   - Выберите **"Background Worker"** (НЕ Web Service!)
   - Выберите ваш репозиторий
   - Заполните настройки:
     ```
     Name: telegram-bot
     Environment: Python 3
     Build Command: pip install -r requirements.txt
     Start Command: python bot.py
     Instance Type: Free
     ```

3. **Добавьте переменную окружения:**
   - Environment Variables → Add Environment Variable
   - Key: `BOT_TOKEN`
   - Value: `8111839702:AAHcj8H58Ay6BXY3MQ31mASFVdByKOZda9c`

4. **Создайте сервис:**
   - Нажмите "Create Background Worker"
   - Дождитесь завершения деплоя

### Вариант 2: Обновить файлы на GitHub

Если вы уже загрузили файлы на GitHub, обновите `render.yaml`:

1. **Откройте файл `render.yaml` на GitHub**

2. **Измените `type: web` на `type: worker`:**
   ```yaml
   services:
     - type: worker  # Было: web
       name: telegram-delayed-bot
       env: python
       buildCommand: pip install -r requirements.txt
       startCommand: python bot.py
       envVars:
         - key: BOT_TOKEN
           sync: false
   ```

3. **Сохраните изменения**

4. **Render автоматически обновит сервис**

## 🔍 Проверка

После исправления:

1. Откройте Logs в Render
2. Вы должны увидеть:
   ```
   Бот запущен!
   ```

3. Найдите бота в Telegram
4. Отправьте `/start`
5. Бот должен ответить

## 📝 Важно

**Web Service** - для веб-приложений с HTTP-сервером
**Background Worker** - для ботов и фоновых задач

Telegram боты = Background Worker ✅

## 🎯 Пошаговая инструкция

### Шаг 1: Удаление старого сервиса
```
Dashboard → Ваш сервис → Settings → Delete Service
```

### Шаг 2: Создание Background Worker
```
New + → Background Worker → Выбрать репозиторий
```

### Шаг 3: Настройка
```
Name: telegram-bot
Build Command: pip install -r requirements.txt
Start Command: python bot.py
```

### Шаг 4: Переменные окружения
```
BOT_TOKEN = 8111839702:AAHcj8H58Ay6BXY3MQ31mASFVdByKOZda9c
```

### Шаг 5: Создание
```
Create Background Worker → Ждать 2-3 минуты
```

### Шаг 6: Проверка
```
Logs → Должно быть "Бот запущен!"
Telegram → /start → Бот отвечает
```

## ❓ Частые вопросы

**Q: Почему не Web Service?**
A: Web Service требует HTTP-сервер. Telegram боты работают через Long Polling, им нужен Background Worker.

**Q: Нужно ли платить за Background Worker?**
A: Нет, есть бесплатный тариф.

**Q: Что делать, если ошибка осталась?**
A: Проверьте логи на Render. Возможно, проблема в другом.

**Q: Можно ли использовать Web Service?**
A: Нет, для Telegram ботов нужен Background Worker.

## 🚀 После исправления

1. ✅ Бот запущен
2. ✅ Работает 24/7
3. ✅ Логи показывают "Бот запущен!"
4. ✅ Бот отвечает в Telegram

## 📞 Дополнительная помощь

Если проблема не решена:

1. Проверьте логи на Render
2. Убедитесь, что выбран Background Worker
3. Проверьте, что токен правильный
4. Убедитесь, что все файлы загружены на GitHub

---

**Готово!** Теперь ваш бот должен работать! 🎉
