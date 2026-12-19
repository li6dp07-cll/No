import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher

import Nookie
from bToN import build_buttons, build_markup, parse_ids
from bToN_cV import load_labels
from cAsh import (
    build_btn_cycle,
    build_counter,
    build_labels,
    build_lang,
    build_lang_code,
    build_modes,
    build_storage,
)
from cAsh_Two import (
    build_animation,
    build_default,
    build_merge,
    build_note,
)
from cAsh_cV import (
    build_adt,
    build_allowed,
    build_clean,
    build_file_cache,
    build_pending,
    build_restrict,
)
from Reply import BOOT_TEXT

BOT_TOKEN = os.environ.get("boT_TokeN", "")
REDIS_URL = os.environ.get("REDIS_URL")
BOT_NOTICE = os.environ.get("boT_NoTice", "")

logging.basicConfig(level=logging.INFO, stream=sys.stdout)
log = logging.getLogger("voicebot")


async def _notify(bot: Bot, user_id: int, name: str, style: str) -> None:
    try:
        await bot.send_message(
            user_id, BOOT_TEXT, reply_markup=build_markup(name, user_id, style)
        )
    except Exception as exc:
        log.warning("boot notice to %s failed: %s", user_id, exc)


async def send_boot_notice(bot: Bot) -> None:
    await asyncio.gather(
        *[_notify(bot, *entry) for entry in build_buttons(parse_ids(BOT_NOTICE))]
    )


async def main() -> None:
    bot = Bot(token=BOT_TOKEN)
    dispatcher = Dispatcher(storage=build_storage(REDIS_URL))
    admin_ids = parse_ids(BOT_NOTICE)
    labels = build_labels(REDIS_URL)
    await load_labels(labels)
    Nookie.register(
        dispatcher,
        build_counter(REDIS_URL),
        build_modes(REDIS_URL),
        build_adt(REDIS_URL),
        build_lang(REDIS_URL),
        build_lang_code(REDIS_URL),
        build_btn_cycle(REDIS_URL),
        build_animation(REDIS_URL),
        build_note(REDIS_URL),
        build_default(REDIS_URL),
        build_file_cache(REDIS_URL),
        build_allowed(REDIS_URL),
        build_pending(REDIS_URL),
        build_restrict(REDIS_URL),
        build_clean(REDIS_URL),
        build_merge(REDIS_URL),
        labels,
        admin_ids,
    )
    await send_boot_notice(bot)
    await dispatcher.start_polling(bot, drop_pending_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
