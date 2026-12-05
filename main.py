import os
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from time import sleep
from urllib.error import HTTPError

from api import LetiApi, TelegramApi
from schedule import ScheduleBot


MOSCOW = timezone(timedelta(hours=3))


def run(telegram, bot):
    offset = 0
    print("Бот запущен. Для остановки нажмите Ctrl+C.")
    while True:
        try:
            updates = telegram.updates(offset)
        except HTTPError as error:
            if error.code in (401, 404):
                print("Telegram не принял токен. Проверьте TELEGRAM_BOT_TOKEN.")
                return
            if error.code == 409:
                print("Уже работает другой экземпляр бота или настроен webhook.")
                return
            print(f"Ошибка запроса Telegram: HTTP {error.code}.")
            sleep(3)
            continue
        except (OSError, HTTPException, ValueError, KeyError, TypeError):
            print("Нет ответа от Telegram. Повтор через 3 секунды.")
            sleep(3)
            continue

        for update in updates:
            if not isinstance(update, dict) or type(update.get("update_id")) is not int:
                print("Пропущено обновление Telegram без корректного номера.")
                continue
            offset = update["update_id"] + 1
            message = update.get("message")
            if message is None:
                continue
            if not isinstance(message, dict):
                print("Пропущено сообщение Telegram неверного формата.")
                continue
            chat = message.get("chat")
            if not isinstance(chat, dict) or type(chat.get("id")) is not int:
                print("Пропущено сообщение Telegram без номера чата.")
                continue
            text = message.get("text")
            if not isinstance(text, str):
                answer = "Отправьте команду текстом. Список команд: /help"
            else:
                answer = bot.answer(text, datetime.now(MOSCOW))
            try:
                telegram.send(chat["id"], answer)
            except (OSError, HTTPException, ValueError, KeyError, TypeError):
                print("Не удалось отправить ответ в Telegram.")


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("Задайте переменную окружения TELEGRAM_BOT_TOKEN.")
        return
    try:
        run(TelegramApi(token), ScheduleBot(LetiApi()))
    except KeyboardInterrupt:
        print("\nБот остановлен.")


if __name__ == "__main__":
    main()
