import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram_dialog import setup_dialogs
from dotenv import load_dotenv

from bot.clients import APIClient
from bot.handlers import common, task_dialog
from bot.middlewares import ApiClientMiddleware


async def main():
    # Загружаем переменные из .env
    load_dotenv()

    # Настройка логов
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        stream=sys.stdout,
    )

    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        logging.error("BOT_TOKEN not found in .env")
        return

    # 1. Инициализация ресурсов
    bot = Bot(token=bot_token)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Клиент API (создаем один раз)
    api_client = APIClient()

    try:
        # 2. Регистрация Middleware (Внедрение зависимостей)
        dp.update.middleware(ApiClientMiddleware(api_client))

        # 3. Регистрация роутеров
        dp.include_router(common.router)
        dp.include_router(task_dialog.dialog_router)

        # 4. Настройка диалогов
        setup_dialogs(dp)

        logging.info("Bot started...")
        await dp.start_polling(bot)

    finally:
        # 5. Graceful Shutdown
        logging.info("Shutting down...")
        await api_client.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot stopped!")
