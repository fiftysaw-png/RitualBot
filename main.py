import asyncio
import logging
import sys

from aiogram import Dispatcher
from aiogram.exceptions import TelegramNetworkError
from aiogram.fsm.storage.memory import MemoryStorage

from bot.client import create_bot
from bot.config import settings
from bot.handlers import setup_routers
from bot.middlewares.auth import AuthMiddleware
from bot.middlewares.db import DbSessionMiddleware
from bot.seed import seed_categories
from bot.services.reminders import run_scheduled_jobs
from database.session import async_session, init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

NETWORK_HELP = """
Не удалось подключиться к Telegram (api.telegram.org).

Что сделать:
1. Включите VPN (Telegram API часто недоступен без VPN в РФ).
2. Или укажите прокси в .env, например:
   BOT_PROXY=socks5://127.0.0.1:10808
   (порт смотрите в Clash / V2Ray / другом клиенте)
3. Проверьте в браузере: https://api.telegram.org
"""


async def on_startup() -> None:
    await init_db()
    async with async_session() as session:
        await seed_categories(session)


async def main() -> None:
    await on_startup()
    bot = create_bot()
    if settings.bot_proxy:
        logger.info("Using proxy: %s", settings.bot_proxy)

    try:
        me = await bot.get_me()
        logger.info("Bot connected: @%s", me.username)
    except TelegramNetworkError:
        print(NETWORK_HELP, file=sys.stderr)
        raise

    dp = Dispatcher(storage=MemoryStorage())
    dp.update.middleware(DbSessionMiddleware())
    dp.update.middleware(AuthMiddleware())
    dp.include_router(setup_routers())

    async def scheduler_loop() -> None:
        while True:
            try:
                await run_scheduled_jobs(bot)
            except Exception:
                logger.exception("Scheduler error")
            await asyncio.sleep(3600)

    scheduler_task = asyncio.create_task(scheduler_loop())
    try:
        await dp.start_polling(bot)
    finally:
        scheduler_task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
