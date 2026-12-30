import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher

import Nookie_cV
from MesSA_cV import send_bot_msg_to_chat
from MesSA_dAd import load_bot_msgs
from bToN import (
    build_buttons,
    build_markup,
    load_first_id_name,
    parse_ids,
    send_with_safe_markup,
)
from bToN_dAd import load_labels
from cAsH import (
    build_clean,
    build_file_cache,
    build_modes,
    build_pending,
    build_restrict,
)
from cAsH_Two import (
    build_btn_cycle,
    build_counter,
    build_lang,
    build_lang_code,
    build_storage,
)

from cAsH_dAd import (
    build_admin_media,
    build_adt,
    build_allowed,
    build_animation,
    build_bot_msgs,
    build_default,
    build_labels,
    build_merge,
    build_note_reply,
    build_note,
    init_states,
    load_admin_media,
)

BOT_TOKEN = os.environ.get("boT_TokeN", "")
REDIS_URL = os.environ.get("REDIS_URL")
BOT_NOTICE = os.environ.get("boT_NoTice", "")

logging.basicConfig(level=logging.INFO, stream=sys.stdout)
log = logging.getLogger("voicebot")


async def _notify(bot: Bot, user_id: int, name: str | None, style: str) -> None:
    try:
        markup = build_markup(name, user_id, style) if name else None
        await send_with_safe_markup(
            send_bot_msg_to_chat,
            bot,
            user_id,
            "boot_text",
            reply_markup=markup,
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
    init_states(REDIS_URL)
    labels = build_labels(REDIS_URL)
    admin_media = build_admin_media(REDIS_URL)
    bot_msgs = build_bot_msgs(REDIS_URL)
    await load_labels(labels)
    await load_admin_media(admin_media)
    await load_bot_msgs(bot_msgs)
    await load_first_id_name(bot)
    Nookie_cV.register(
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
        build_note_reply(REDIS_URL),
        labels,
        admin_media,
        bot_msgs,
        admin_ids,
    )
    await send_boot_notice(bot)
    await dispatcher.start_polling(bot, drop_pending_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
