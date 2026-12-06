from asyncio import run
from contextlib import suppress
from os import environ
from re import findall
from shutil import rmtree

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.redis import RedisStorage

boT_TokeN = environ["boT_TokeN"]
REDIS_URL = environ["REDIS_URL"]
boT_NoTice = "/".join(findall(r"\d+", environ.get("boT_NoTice", "")))


async def main():
    from cAsh import init_db, set_notice_ids
    from Nookie import rOuter
    from Reply import BOT_UP
    from TrANs import DOWNLOAD

    db = init_db(REDIS_URL)
    try:
        set_notice_ids(boT_NoTice)

        with suppress(OSError):
            rmtree(DOWNLOAD, ignore_errors=True)

        bot = Bot(boT_TokeN)
        for chat_id in boT_NoTice.split("/"):
            with suppress(TelegramAPIError):
                await bot.send_message(int(chat_id), BOT_UP)

        dp = Dispatcher(storage=RedisStorage(redis=db))
        dp.include_router(rOuter)
        await dp.start_polling(bot)
    finally:
        await db.aclose()


if __name__ == "__main__":
    run(main())
