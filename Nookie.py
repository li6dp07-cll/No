import logging
import re

from aiogram import F
from aiogram.types import Message

import Nookie_Two
from Reply import (
    ADMIN_COMMANDS,
    BOT_TRIGGER,
    BUTTON_NAMES,
    EDIT_KEYWORDS,
    MODE_ANIMATION,
    MODE_DENIED,
    MODE_MSG,
    MODE_NOTE,
    MODE_VOICE,
    RANDOM_REPLIES,
)
from bToN import build_mode_markup, build_specific_markup
from cAsh import get_mode_key
from ediT import handle_pending_edit, set_edit_state
from MesSA import process_url
from MesSA_Two import handle_admin_logic, handle_media_request, handle_translation_logic

log = logging.getLogger("voicebot")
URL_RE = re.compile(r"https?://\S+")


def _parse_callback(data: str) -> tuple[str, str | None, int, str] | None:
    if not data or "|" not in data:
        return None
    head, owner_part, mode_key = data.split("|", 2)
    if ":" in head:
        action, field = head.split(":", 1)
    else:
        action, field = head, None
    return action, field, int(owner_part), mode_key


async def _random_markup(btn_cycle, chat_id: int):
    total = len(BUTTON_NAMES)
    index = await btn_cycle.get_index(chat_id)
    markup = build_specific_markup(index)
    await btn_cycle.advance(chat_id, total)
    return markup


async def _deny(callback, user_id: int, owner_id: int) -> bool:
    if user_id != owner_id:
        await callback.answer(MODE_DENIED, show_alert=True)
        return True
    return False


async def handle_message(message: Message, bot, counter, modes, adt, lang, lang_code, btn_cycle, animation, note, default, file_cache) -> None:
    if message.chat.type == "channel":
        return
    if not message.text:
        return
    text = message.text.strip()
    chat_id, user_id, mode_key = get_mode_key(message)
    is_private = message.chat.type == "private"

    if await handle_pending_edit(message, bot, file_cache):
        return

    if message.reply_to_message and text in (MODE_NOTE, MODE_VOICE, MODE_ANIMATION):
        if await handle_media_request(message, bot, text, animation, note, file_cache):
            return

    if message.reply_to_message and text.startswith(EDIT_KEYWORDS):
        reply = message.reply_to_message
        if reply.voice or reply.video_note or reply.video or reply.animation or reply.document:
            await set_edit_state(message, bot)
            return

    if url_match := URL_RE.search(text):
        url = url_match.group(0)
        if "t.me/" in url or "telegram.me/" in url:
            if is_private:
                index = await counter.next_index(user_id, len(RANDOM_REPLIES))
                await message.reply(RANDOM_REPLIES[index], reply_markup=await _random_markup(btn_cycle, chat_id))
            return
        current_mode = await modes.get(mode_key)
        await process_url(message, bot, url, mode_key, current_mode, animation, note, default, file_cache)
        return

    if text in ADMIN_COMMANDS:
        if await handle_admin_logic(message, bot, mode_key, adt):
            markup = build_mode_markup(await modes.get(mode_key), await lang.get(mode_key), user_id, mode_key, is_private)
            sent_message = await message.reply(MODE_MSG, reply_markup=markup)
            if not is_private:
                old_messages = await adt.get_messages(mode_key)
                old_messages.append(sent_message.message_id)
                await adt.save_messages(mode_key, old_messages)
            return

    if is_private and await lang.get(mode_key):
        translated = await handle_translation_logic(text, mode_key, lang_code)
        if translated:
            await message.reply(translated)
            return

    if is_private or text == BOT_TRIGGER:
        index = await counter.next_index(user_id, len(RANDOM_REPLIES))
        await message.reply(RANDOM_REPLIES[index], reply_markup=await _random_markup(btn_cycle, chat_id))


def make_handler(counter, modes, adt, lang, lang_code, btn_cycle, animation, note, default, file_cache):
    async def on_message(message, bot):
        return await handle_message(
            message, bot, counter, modes, adt, lang, lang_code,
            btn_cycle, animation, note, default, file_cache,
        )

    async def on_callback(callback):
        return await Nookie_Two.handle_callback(
            callback, modes, adt, lang, lang_code,
            animation, note, default,
        )

    return on_message, on_callback


def register(dispatcher, counter, modes, adt, lang, lang_code, btn_cycle, animation, note, default, file_cache):
    handler, callback = make_handler(counter, modes, adt, lang, lang_code, btn_cycle, animation, note, default, file_cache)
    dispatcher.message.register(handler, F.text)
    dispatcher.callback_query.register(callback)
