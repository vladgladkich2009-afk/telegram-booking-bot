import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from app.core.config import settings
from app.core.scheduler import start_scheduler, stop_scheduler
from app.handlers import client, admin

# Настройка логирования
logging.basicConfig(level=logging.INFO)

async def main():
    bot = Bot(token=settings.BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    
    # Подключаем роутеры
    dp.include_router(admin.router)
    dp.include_router(client.router)
    
    # Запускаем планировщик
    start_scheduler(bot)
    
    print("🚀 Бот запущен и готов к работе...")
    try:
        await dp.start_polling(bot)
    finally:
        # Останавливаем планировщик при выключении бота
        stop_scheduler()
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())