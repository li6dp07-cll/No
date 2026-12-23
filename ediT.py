import os
import random

from aiogram import Bot
from aiogram.types import FSInputFile, Message

from FFMpe import _trim, _trim_reencode, _trim_voice_reencode
from MesSA_Two import download_tg_file, run_ffmpeg_op
from MesSA_dAd import edit_bot_msg
from TrANs import cleanup, user_dir
from bToN import next_markup
from cAsH import FileIdCache
from cAsH_Two import safe_delete
from cAsH_dAd import EDIT_STATE
from ediT_Two import (
    _edit_prompt_media,
    _file_id_of,
    _reply_cached,
    _send_file,
)
from ediT_cV import _extract_media, _parse_edit_range
from ediT_dAd import _EDIT_MEDIA_BUILDERS, _FORCED_EXT, _MEDIA_NAMES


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
    in_path = os.path.join(workdir, base)
    try:
        await download_tg_file(bot, file_id, in_path)
        forced = _FORCED_EXT.get(media_type, src_ext)
        out_path = os.path.join(workdir, f"{base}{forced}")
        if media_type == "voice":
            trim_func = _trim_voice_reencode
        elif media_type in ("note", "animation"):
            trim_func = _trim_reencode
        else:
            trim_func = _trim
        success = await run_ffmpeg_op(
            message, trim_func, in_path, out_path, start_value, end_value
        )
        if success:
            markup = await next_markup(btn_cycle, chat_id)
            if media_type in _EDIT_MEDIA_BUILDERS:
                filename = None
                thumb_path = None
                if media_type == "audio" and media_message.audio:
                    filename = media_message.audio.file_name
                    if media_message.audio.thumbnail:
                        thumb_path = os.path.join(workdir, f"{base}_thumb.jpg")
                        await download_tg_file(
                            bot, media_message.audio.thumbnail.file_id, thumb_path
                        )
                sent = await _edit_prompt_media(
                    prompt_message,
                    media_type,
                    FSInputFile(out_path, filename=filename),
                    markup,
                    media_message,
                    thumb_path,
                )
                edited = True
            else:
                sent = await _send_file(message, media_type, out_path, markup)
            await file_cache.set_by_source(
                file_id, action, detail, _file_id_of(sent, media_type)
            )
        else:
            await edit_bot_msg(prompt_message, "edit_fail_msg", args=fail_args)
            edited = True
    except Exception:
        await edit_bot_msg(prompt_message, "edit_fail_msg", args=fail_args)
        edited = True
    finally:
        if not edited:
            await safe_delete(prompt_message)
        cleanup(user_id, temp_id)
    return True
