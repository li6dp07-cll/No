import logging
import re

from aiogram import F
from aiogram.types import Message

import Nookie_Two
from Nookie_cV import (
    _open_section,
    _pick_random_reply,
    _record_adt_message,
    _reject_unmerged,
    mode_markup,
    notify_intruder,
)
from Reply import (
    ADMIN_COMMANDS,
    BOT_TRIGGER,
    EDIT_KEYWORDS,
    LABEL_BACKUP_NAME,
    MERGE_APPLY,
    MERGE_KEYWORD,
    MODE_ANIMATION,
    MODE_DEFAULT,
    MODE_LANG,
    MODE_MSG,
    MODE_NOTE,
    MODE_VOICE,
    RANDOM_REPLIES,
)
from bToN import next_markup
from bToN_cV import apply_labels_backup, handle_label_change
from cAsh import PENDING_MESSAGES, get_mode_key, safe_delete
from ediT import set_edit_state
from ediT_Two import handle_pending_edit
from MesSA import process_url
from MesSA_cV import check_is_admin
from MesSA_Two import (
    handle_admin_logic,
    handle_media_request,
    handle_translation_logic,
)
from sTick import handle_merge_keyword

log = logging.getLogger("voicebot")
URL_RE = re.compile(r"https?://\S+")


async def handle_message(
    message: Message,
    bot,
    counter,
    modes,
    adt,
    lang,
    lang_code,
    btn_cycle,
    animation,
    note,
    default,
    file_cache,
    allowed,
    pending,
    restrict,
    clean,
    merge,
    labels,
    admin_ids,
) -> None:
    if message.chat.type == "channel":
        return
    is_private = message.chat.type == "private"
    target_id = (
        message.from_user.id if is_private and message.from_user else message.chat.id
    )
    permitted = target_id in admin_ids or await allowed.is_allowed(target_id)
    if not permitted:
        PENDING_MESSAGES[target_id] = message
        if not await pending.recently_notified(target_id):
            await pending.mark(target_id)
            await notify_intruder(bot, message, target_id, admin_ids)
        return
    if message.document and is_private and admin_ids and target_id == admin_ids[0]:
        if (message.document.file_name or "") == LABEL_BACKUP_NAME:
            tg_file = await bot.get_file(message.document.file_id)
            buf = await bot.download_file(tg_file.file_path)
            raw = buf.read() if hasattr(buf, "read") else bytes(buf)
            if await apply_labels_backup(raw, labels):
                chat_id, user_id, mode_key = get_mode_key(message)
                markup = await mode_markup(
                    modes, lang, restrict, clean, user_id, mode_key, True, True
                )
                await message.reply(MODE_MSG, reply_markup=markup)
            return
    if not message.text:
        return
    text = message.text.strip()
    chat_id, user_id, mode_key = get_mode_key(message)
    invalid_merge = text not in (MERGE_KEYWORD, MERGE_APPLY) or (
        text == MERGE_APPLY
        and (not message.reply_to_message or not message.reply_to_message.video_note)
    )
    if invalid_merge and await _reject_unmerged(message, merge, user_id):
        return
    if await handle_label_change(message, bot, text, labels, admin_ids[0]):
        return
    if await handle_pending_edit(message, bot, file_cache, btn_cycle):
        return
    if message.reply_to_message and text in (MODE_NOTE, MODE_VOICE, MODE_ANIMATION):
        if await handle_media_request(
            message, bot, text, animation, note, file_cache, btn_cycle
        ):
            return
    if message.reply_to_message and text in (MERGE_KEYWORD, MERGE_APPLY):
        if await handle_merge_keyword(
            message, bot, text, merge, note, file_cache, btn_cycle
        ):
            return
    if message.reply_to_message and text.startswith(EDIT_KEYWORDS):
        reply = message.reply_to_message
        if (
            reply.voice
            or reply.video_note
            or reply.video
            or reply.animation
            or reply.document
        ):
            await set_edit_state(message, bot)
            return
    if url_match := URL_RE.search(text):
        url = url_match.group(0)
        if "t.me/" in url or "telegram.me/" in url:
            if is_private:
                index = await counter.next_index(user_id, len(RANDOM_REPLIES))
                await message.reply(
                    _pick_random_reply(index),
                    reply_markup=await next_markup(btn_cycle, chat_id),
                )
            return
        use_answer = await clean.is_clean(mode_key)
        if use_answer:
            await safe_delete(message)
        if not is_private and await restrict.is_restricted(mode_key):
            if not await check_is_admin(bot, chat_id, user_id):
                return
        current_mode = await modes.get(mode_key)
        await process_url(
            message,
            bot,
            url,
            mode_key,
            current_mode,
            animation,
            note,
            default,
            file_cache,
            btn_cycle,
            use_answer,
        )
        return
    if text in ADMIN_COMMANDS:
        if await handle_admin_logic(message, bot, mode_key, adt):
            show_backup = is_private and bool(admin_ids) and user_id == admin_ids[0]
            markup = await mode_markup(
                modes,
                lang,
                restrict,
                clean,
                user_id,
                mode_key,
                is_private,
                show_backup,
            )
            sent_message = await message.reply(MODE_MSG, reply_markup=markup)
            if not is_private:
                await _record_adt_message(adt, mode_key, sent_message.message_id)
            return
    if text in (MODE_ANIMATION, MODE_NOTE, MODE_DEFAULT) or (
        text == MODE_LANG and is_private
    ):
        if is_private or await check_is_admin(bot, chat_id, user_id):
            await _open_section(
                message,
                bot,
                text,
                user_id,
                mode_key,
                modes,
                adt,
                animation,
                note,
                default,
                lang,
                lang_code,
                is_private,
            )
            return
    if is_private and await lang.get(mode_key):
        translated = await handle_translation_logic(text, mode_key, lang_code)
        if translated:
            await message.reply(translated)
            return
    if is_private or text == BOT_TRIGGER:
        index = await counter.next_index(user_id, len(RANDOM_REPLIES))
        await message.reply(
            _pick_random_reply(index),
            reply_markup=await next_markup(btn_cycle, chat_id),
        )


def make_handler(
    counter,
    modes,
    adt,
    lang,
    lang_code,
    btn_cycle,
    animation,
    note,
    default,
    file_cache,
    allowed,
    pending,
    restrict,
    clean,
    merge,
    labels,
    admin_ids,
):
    async def on_message(message, bot):
        return await handle_message(
            message,
            bot,
            counter,
            modes,
            adt,
            lang,
            lang_code,
            btn_cycle,
            animation,
            note,
            default,
            file_cache,
            allowed,
            pending,
            restrict,
            clean,
            merge,
            labels,
            admin_ids,
        )

    async def on_callback(callback):
        return await Nookie_Two.handle_callback(
            callback,
            modes,
            adt,
            lang,
            lang_code,
            animation,
            note,
            default,
            allowed,
            restrict,
            clean,
            admin_ids,
            counter,
            btn_cycle,
            file_cache,
            pending,
            merge,
            labels,
            handle_message,
        )

    return on_message, on_callback


def register(
    dispatcher,
    counter,
    modes,
    adt,
    lang,
    lang_code,
    btn_cycle,
    animation,
    note,
    default,
    file_cache,
    allowed,
    pending,
    restrict,
    clean,
    merge,
    labels,
    admin_ids,
):
    handler, callback = make_handler(
        counter,
        modes,
        adt,
        lang,
        lang_code,
        btn_cycle,
        animation,
        note,
        default,
        file_cache,
        allowed,
        pending,
        restrict,
        clean,
        merge,
        labels,
        admin_ids,
    )
    dispatcher.message.register(handler, F.text | F.document)
    dispatcher.callback_query.register(callback)
