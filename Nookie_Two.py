import re

from aiogram import F
from aiogram.types import Message

from MesSA_Two import check_is_admin, download_tg_bytes
from MesSA_cV import handle_admin_logic, handle_translation_logic, process_url
from MesSA_dAd import send_bot_msg
from Nookie import notify_intruder
from Nookie_dAd import _record_adt_message, _reject_note_reply, _reject_unmerged
from Nookie_cV import (
    _open_section,
    send_owner_mode_menu,
    send_random_reply,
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
    MODE_NOTE,
    MODE_VOICE,
    NOTE_REPLY_APPLY,
    NOTE_REPLY_KEYWORD,
)
from Scoby import apply_backup_bytes
from Scoby_Two import handle_callback
from Scoby_dAd import (
    handle_admin_media_assign,
    handle_bot_msg_change,
    handle_label_change,
)
from cAsH_Two import PENDING_MESSAGES, get_mode_key, safe_delete
from ediT import handle_pending_edit
from ediT_dAd import set_edit_state
from sTick import handle_media_request
from sTick_cV import handle_merge_keyword, handle_note_reply_keyword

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
    note_reply,
    labels,
    admin_media,
    bot_msgs,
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
    raw_text = message.text.strip() if message.text else None
    if admin_ids and await handle_admin_media_assign(
        message, raw_text, admin_media, admin_ids[0]
    ):
        return
    if admin_ids and await handle_bot_msg_change(
        message, bot, raw_text, bot_msgs, admin_ids[0]
    ):
        return
    if message.document and is_private and admin_ids and target_id == admin_ids[0]:
        if (message.document.file_name or "") == LABEL_BACKUP_NAME:
            raw = await download_tg_bytes(bot, message.document.file_id)
            if await apply_backup_bytes(raw, labels, admin_media, bot_msgs):
                _, user_id, mode_key = get_mode_key(message)
                await send_owner_mode_menu(
                    message,
                    modes,
                    lang,
                    restrict,
                    clean,
                    user_id,
                    mode_key,
                    True,
                    admin_ids,
                )
            return
    if not raw_text:
        return
    text = raw_text
    chat_id, user_id, mode_key = get_mode_key(message)
    invalid_merge = text not in (MERGE_KEYWORD, MERGE_APPLY) or (
        text == MERGE_APPLY
        and (not message.reply_to_message or not message.reply_to_message.video_note)
    )
    if invalid_merge and await _reject_unmerged(message, merge, user_id):
        return
    invalid_note_reply = text not in (NOTE_REPLY_KEYWORD, NOTE_REPLY_APPLY) or (
        text == NOTE_REPLY_APPLY and not message.reply_to_message
    )
    if invalid_note_reply and await _reject_note_reply(message, note_reply, user_id):
        return
    if admin_ids and await handle_label_change(
        message, bot, text, labels, admin_ids[0], send_bot_msg
    ):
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
    if message.reply_to_message and text in (NOTE_REPLY_KEYWORD, NOTE_REPLY_APPLY):
        if await handle_note_reply_keyword(message, text, note_reply):
            return
    if message.reply_to_message and text.startswith(EDIT_KEYWORDS):
        reply = message.reply_to_message
        if (
            reply.voice
            or reply.video_note
            or reply.video
            or reply.animation
            or reply.document
            or reply.audio
        ):
            await set_edit_state(message, bot)
            return
    if url_match := URL_RE.search(text):
        url = url_match.group(0)
        if "t.me/" in url or "telegram.me/" in url:
            if is_private:
                await send_random_reply(message, counter, btn_cycle, user_id, chat_id)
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
            sent_message = await send_owner_mode_menu(
                message,
                modes,
                lang,
                restrict,
                clean,
                user_id,
                mode_key,
                is_private,
                admin_ids,
            )
            if not is_private:
                await _record_adt_message(adt, mode_key, sent_message.message_id)
            return
    if text in (MODE_ANIMATION, MODE_NOTE, MODE_DEFAULT) or (
        text == MODE_LANG and is_private
    ):
        if is_private or await check_is_admin(bot, chat_id, user_id):
            sent = await _open_section(
                message,
                text,
                user_id,
                mode_key,
                modes,
                animation,
                note,
                default,
                lang,
                lang_code,
            )
            if not is_private:
                await _record_adt_message(adt, mode_key, sent.message_id)
            return
    if is_private and await lang.get(mode_key):
        translated = await handle_translation_logic(text, mode_key, lang_code)
        if translated:
            await message.reply(translated)
            return
    if is_private or text == BOT_TRIGGER:
        await send_random_reply(message, counter, btn_cycle, user_id, chat_id)




