import random

from aiogram import Bot
from aiogram.types import Message

from MesSA_Two import edit_bot_msg
from TrANs import cleanup, user_dir
from cAsH import FileIdCache
from types import SimpleNamespace

from cAsH_Two import safe_delete
from cAsH_dAd import EDIT_STATE
from ediT_Two import _edit_prompt_media, _run_edit_and_send
from ediT_cV import _parse_edit_range
from ediT_dAd import _EDIT_MEDIA_BUILDERS, _MEDIA_NAMES, _reply_cached


async def handle_pending_edit(
    message: Message, bot: Bot, file_cache: FileIdCache, btn_cycle
) -> bool:
    user_id = message.from_user.id
    state = await EDIT_STATE.get(user_id)
    if not state:
        return False
    chat_id = state["chat_id"]
    prompt_id = state["prompt_id"]
    media_type = state["media_type"]
    file_id = state["file_id"]
    src_ext = state.get("src_ext")
    audio_obj = (
        SimpleNamespace(
            file_name=state.get("file_name"),
            title=state.get("title"),
            performer=state.get("performer"),
            thumbnail=SimpleNamespace(file_id=state["thumb_id"]) if state.get("thumb_id") else None,
        )
        if media_type == "audio"
        else None
    )
    media_message = SimpleNamespace(message_id=state["media_msg_id"], audio=audio_obj)
    prompt_message = SimpleNamespace(
        chat=SimpleNamespace(id=chat_id),
        message_id=prompt_id,
        text=" ",
        edit_text=lambda text, **kw: bot.edit_message_text(text, chat_id=chat_id, message_id=prompt_id, **kw),
        edit_media=lambda media, **kw: bot.edit_message_media(media, chat_id=chat_id, message_id=prompt_id, **kw),
        delete=lambda: bot.delete_message(chat_id=chat_id, message_id=prompt_id),
    )
    fail_args = (_MEDIA_NAMES[media_type],)
    if src_ext is None and media_type in ("video", "document", "audio"):
        await EDIT_STATE.clear(user_id)
        await edit_bot_msg(prompt_message, "edit_fail_msg", args=fail_args)
        return True
    parsed_range = _parse_edit_range(message.text)
    if not parsed_range:
        attempts = state.get("attempts", 0) + 1
        if attempts >= 2:
            await EDIT_STATE.clear(user_id)
        else:
            state["attempts"] = attempts
            await EDIT_STATE.set(user_id, state)
        await edit_bot_msg(prompt_message, "edit_fail_msg", args=fail_args)
        return True
    await EDIT_STATE.clear(user_id)
    start_value, end_value = parsed_range
    detail = f"{start_value}:{end_value}"
    action = f"edit_{media_type}"
    edited = False
    cached = await file_cache.get_by_source(file_id, action, detail)
    if cached:
        try:
            markup = None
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
