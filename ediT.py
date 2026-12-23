import random

from aiogram import Bot
from aiogram.types import Message

from MesSA_Two import edit_bot_msg
from TrANs import cleanup, user_dir
from bToN import next_markup
from cAsH import FileIdCache
from cAsH_Two import safe_delete
from cAsH_dAd import EDIT_STATE
from ediT_Two import _edit_prompt_media, _run_edit_and_send
from ediT_cV import _extract_media, _parse_edit_range
from ediT_dAd import _EDIT_MEDIA_BUILDERS, _MEDIA_NAMES, _reply_cached


async def handle_pending_edit(
    message: Message, bot: Bot, file_cache: FileIdCache, btn_cycle
) -> bool:
    user_id = message.from_user.id
    if user_id not in EDIT_STATE:
        return False
    state = EDIT_STATE.pop(user_id)
    media_message = state["msg"]
    prompt_message = state["prompt"]
    media = _extract_media(media_message)
    if not media:
        return False
    media_type, file_id, src_ext = media
    fail_args = (_MEDIA_NAMES[media_type],)
    if src_ext is None and media_type in ("video", "document", "audio"):
        await edit_bot_msg(prompt_message, "edit_fail_msg", args=fail_args)
        return True
    parsed_range = _parse_edit_range(message.text)
    if not parsed_range:
        await edit_bot_msg(prompt_message, "edit_fail_msg", args=fail_args)
        return True
    start_value, end_value = parsed_range
    detail = f"{start_value}:{end_value}"
    action = f"edit_{media_type}"
    chat_id = message.chat.id
    edited = False
    cached = await file_cache.get_by_source(file_id, action, detail)
    if cached:
        try:
            markup = await next_markup(btn_cycle, chat_id)
            if media_type in _EDIT_MEDIA_BUILDERS:
                await _edit_prompt_media(
                    prompt_message, media_type, cached, markup, media_message
                )
                edited = True
            else:
                await _reply_cached(message, media_type, cached, markup)
                await safe_delete(prompt_message)
            return True
        except Exception:
            await file_cache.delete_by_source(file_id, action, detail)
    temp_id = random.randint(100000, 999999)
    workdir = user_dir(user_id, temp_id)
    base = str(media_message.message_id)
    try:
        edited = await _run_edit_and_send(
            message,
            bot,
            media_message,
            prompt_message,
            media_type,
            file_id,
            src_ext,
            start_value,
            end_value,
            action,
            detail,
            fail_args,
            workdir,
            base,
            file_cache,
            btn_cycle,
        )
    except Exception:
        await edit_bot_msg(prompt_message, "edit_fail_msg", args=fail_args)
        edited = True
    finally:
        if not edited:
            await safe_delete(prompt_message)
        cleanup(user_id, temp_id)
    return True
