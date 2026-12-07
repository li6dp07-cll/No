import asyncio
import os

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage

from MesSA import router as message_router
from Nookie import router as execution_router
from Reply import STARTUP_NOTICE


boT_TokeN = os.getenv("boT_TokeN")
REDIS_URL = os.getenv("REDIS_URL")
boT_NoTice = os.getenv("boT_NoTice")


async def notify_startup(bot: Bot) -> None:
    if not boT_NoTice:
        return
    for raw_id in boT_NoTice.split("/"):
        raw_id = raw_id.strip()
        if not raw_id.isdigit():
            continue
        try:
            await bot.send_message(int(raw_id), STARTUP_NOTICE)
        except Exception:
            continue


async def main() -> None:
    bot = Bot(token=boT_TokeN)
    storage = RedisStorage.from_url(REDIS_URL)
    dp = Dispatcher(storage=storage)
    dp.include_router(message_router)
    dp.include_router(execution_router)
    await notify_startup(bot)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
