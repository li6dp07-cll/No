import logging
import re

from aiogram import Bot, F
from aiogram.types import CallbackQuery, Message

from Reply import (
    ADMIN_COMMANDS,
    BOT_TRIGGER,
    BUTTON_NAMES,
    EDIT_KEYWORDS,
    LANG_MSG,
    MODE_DENIED,
    MODE_MSG,
    MODE_NOTE,
    MODE_STICKER,
    MODE_VOICE,
    RANDOM_REPLIES,
    STICKER_MSG,
)
from bToN import (
    build_default_markup,
    build_dimensions_markup,
    build_lang_markup,
    build_mode_markup,
    build_specific_markup,
    build_sticker_markup,
)
from cAsh import (
    AdtStorage,
    ButtonCycleStorage,
    DefaultSettings,
    FileIdCache,
    LangCodeStorage,
    LangStorage,
    ModeStorage,
    ReplyCounter,
    StickerSettings,
    get_mode_key,
)
from ediT import handle_pending_edit, set_edit_state
from MesSA import (
    handle_admin_logic,
    handle_media_request,
    handle_translation_logic,
    process_url,
)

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


def make_handler(counter, modes, adt, lang, lang_code, btn_cycle, sticker, default, file_cache):
    async def _random_markup(chat_id: int):
        total = len(BUTTON_NAMES)
        index = await btn_cycle.get_index(chat_id)
        markup = build_specific_markup(index)
        await btn_cycle.advance(chat_id, total)
        return markup

    async def _deny(callback: CallbackQuery, user_id: int, owner_id: int) -> bool:
        if user_id != owner_id:
            await callback.answer(MODE_DENIED, show_alert=True)
            return True
        return False

    async def _apply_toggle(field: str, mode_key: str) -> str:
        current_mode = await modes.get(mode_key)
        if current_mode == field:
            previous = await modes.get_previous(mode_key)
            new_mode = previous if previous else "default"
        else:
            await modes.set_previous(mode_key, current_mode)
            new_mode = field
        await modes.set(mode_key, new_mode)
        return new_mode

    async def on_message(message: Message, bot: Bot):
        if message.chat.type == "channel":
            return
        if not message.text:
            return
        text = message.text.strip()
        chat_id, user_id, mode_key = get_mode_key(message)
        is_private = message.chat.type == "private"

        if await handle_pending_edit(message, bot, file_cache):
            return

        if message.reply_to_message and text in (MODE_NOTE, MODE_VOICE, MODE_STICKER):
            if await handle_media_request(message, bot, text, sticker, file_cache):
                return

        if message.reply_to_message and text.startswith(EDIT_KEYWORDS):
            if message.reply_to_message.voice or message.reply_to_message.video_note or message.reply_to_message.video:
                await set_edit_state(message, bot)
                return

        if url_match := URL_RE.search(text):
            url = url_match.group(0)
            if "t.me/" in url or "telegram.me/" in url:
                if is_private:
                    index = await counter.next_index(user_id, len(RANDOM_REPLIES))
                    await message.reply(RANDOM_REPLIES[index], reply_markup=await _random_markup(chat_id))
                return
            current_mode = await modes.get(mode_key)
            await process_url(message, bot, url, mode_key, current_mode, sticker, default, file_cache)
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
            await message.reply(RANDOM_REPLIES[index], reply_markup=await _random_markup(chat_id))

    async def on_callback(callback: CallbackQuery):
        if callback.message.chat.type == "channel":
            await callback.answer()
            return
        parsed = _parse_callback(callback.data)
        if not parsed:
            return
        action, field, owner_id, mode_key = parsed
        user_id = callback.from_user.id
        if await _deny(callback, user_id, owner_id):
            return
        is_private = callback.message.chat.type == "private"

        if action in ("lang", "setlang") and not is_private:
            await callback.answer()
            return

        if action == "toggle_state":
            if field == "lang":
                new_lang = not await lang.get(mode_key)
                await lang.set(mode_key, new_lang)
                current_code = await lang_code.get(mode_key)
                await callback.message.edit_reply_markup(
                    reply_markup=build_lang_markup(new_lang, current_code, owner_id, mode_key)
                )
            elif field in ("sticker", "default"):
                current_mode = await modes.get(mode_key)
                if current_mode != field:
                    await modes.set_previous(mode_key, current_mode)
                    await modes.set(mode_key, field)
                else:
                    previous = await modes.get_previous(mode_key)
                    await modes.set(mode_key, previous if previous else "default")
                new_mode = await modes.get(mode_key)
                if field == "sticker":
                    settings = await sticker.get(mode_key)
                    await callback.message.edit_reply_markup(
                        reply_markup=build_sticker_markup(settings, owner_id, mode_key, new_mode == "sticker")
                    )
                else:
                    settings = await default.get(mode_key)
                    await callback.message.edit_reply_markup(
                        reply_markup=build_default_markup(settings, owner_id, mode_key, new_mode == "default")
                    )

        elif action == "back":
            mode_markup = build_mode_markup(await modes.get(mode_key), await lang.get(mode_key), owner_id, mode_key, is_private)
            if field == "default":
                await callback.message.edit_reply_markup(reply_markup=mode_markup)
                await callback.answer()
                return
            await callback.message.edit_text(MODE_MSG, reply_markup=mode_markup)

        elif action == "toggle":
            new_mode = await _apply_toggle(field, mode_key)
            await callback.message.edit_reply_markup(
                reply_markup=build_mode_markup(new_mode, await lang.get(mode_key), owner_id, mode_key, is_private)
            )

        elif action in ("default_menu", "default_set"):
            if action == "default_menu":
                settings = await default.get(mode_key)
            else:
                settings = await default.get(mode_key)
                settings["send_as"] = "video" if field == "video" else "document"
                await default.set(mode_key, settings)
            await callback.message.edit_reply_markup(
                reply_markup=build_default_markup(settings, owner_id, mode_key, await modes.get(mode_key) == "default")
            )

        elif action == "lang":
            await callback.message.edit_text(
                LANG_MSG,
                reply_markup=build_lang_markup(await lang.get(mode_key), await lang_code.get(mode_key), owner_id, mode_key),
            )

        elif action == "setlang":
            await lang_code.set(mode_key, field)
            await callback.message.edit_reply_markup(
                reply_markup=build_lang_markup(await lang.get(mode_key), field, owner_id, mode_key)
            )

        elif action in ("sticker_menu", "sticker_set"):
            if action == "sticker_menu":
                settings = await sticker.get(mode_key)
            else:
                settings = await sticker.get(mode_key)
                if field == "landscape":
                    settings["landscape"] = not settings["landscape"]
                    if settings["landscape"]:
                        settings["portrait"] = False
                elif field == "portrait":
                    settings["portrait"] = not settings["portrait"]
                    if settings["portrait"]:
                        settings["landscape"] = False
                elif field == "double_rotate":
                    settings["double_rotate"] = not settings.get("double_rotate", False)
                elif field == "flip":
                    settings["flip_left"] = not settings["flip_left"]
                await sticker.set(mode_key, settings)
            current_mode = await modes.get(mode_key)
            if action == "sticker_menu":
                await callback.message.edit_text(
                    STICKER_MSG,
                    reply_markup=build_sticker_markup(settings, owner_id, mode_key, current_mode == "sticker"),
                )
            else:
                await callback.message.edit_reply_markup(
                    reply_markup=build_sticker_markup(settings, owner_id, mode_key, current_mode == "sticker")
                )

        elif action in ("dimensions_menu", "dim_ratio"):
            settings = await sticker.get(mode_key)
            if action == "dim_ratio":
                ratio = field.replace("_", ":")
                settings["crop_ratio"] = "none" if settings.get("crop_ratio") == ratio else ratio
                await sticker.set(mode_key, settings)
            await callback.message.edit_reply_markup(
                reply_markup=build_dimensions_markup(settings, owner_id, mode_key)
            )

        await callback.answer()

    return on_message, on_callback


def register(dispatcher, counter, modes, adt, lang, lang_code, btn_cycle, sticker, default, file_cache):
    handler, callback = make_handler(counter, modes, adt, lang, lang_code, btn_cycle, sticker, default, file_cache)
    dispatcher.message.register(handler, F.text)
    dispatcher.callback_query.register(callback)
