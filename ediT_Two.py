import logging
import os
import random
import re

from aiogram import Bot
from aiogram.types import Message

from Reply import (
    EDIT_FAIL_MSG,
    EDIT_SEPARATOR_MSG,
    MEDIA_ANIMATION,
    MEDIA_AUDIO_FILE,
    MEDIA_DOC,
    MEDIA_NOTE,
    MEDIA_VIDEO,
)
from cAsh import safe_delete
from cAsh_Two import FileIdCache
from FFMpe import _trim, _trim_reencode, _trim_voice_reencode
from MesSA import run_ffmpeg_op
from TrANs import cleanup, user_dir
from ediT import (
    EDIT_STATE,
    _FORCED_EXT,
    _extract_media,
    _file_id_of,
    _parse_time,
    _reply_cached,
    _send_file,
)

log = logging.getLogger("voicebot")

_MEDIA_NAMES = {
    "voice": MEDIA_AUDIO_FILE,
    "note": MEDIA_NOTE,
    "animation": MEDIA_ANIMATION,
    "video": MEDIA_VIDEO,
    "document": MEDIA_DOC,
    "audio": MEDIA_AUDIO_FILE,
}


async def handle_pending_edit(
    message: Message, bot: Bot, file_cache: FileIdCache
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
    if src_ext is None and media_type in ("video", "document", "audio"):
        await message.reply(EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type]))
        return True
    text_value = message.text.strip()
    clean_text = re.sub(r"[/\-]", " ", text_value)
    segments = [segment for segment in clean_text.split() if segment]
    if len(segments) == 1:
        start_value, end_value = "0", segments[0].strip()
        if _parse_time(end_value) is None:
            await message.reply(EDIT_SEPARATOR_MSG)
            return True
    elif len(segments) == 2:
        start_value, end_value = segments[0].strip(), segments[1].strip()
        if _parse_time(start_value) is None or _parse_time(end_value) is None:
            await message.reply(EDIT_SEPARATOR_MSG)
            return True
    else:
        await message.reply(EDIT_SEPARATOR_MSG)
        return True
    detail = f"{start_value}:{end_value}"
    action = f"edit_{media_type}"
    cached = await file_cache.get_by_source(file_id, action, detail)
    if cached:
        try:
            await _reply_cached(message, media_type, cached)
            await safe_delete(prompt_message)
            return True
        except Exception:
            await file_cache.delete_by_source(file_id, action, detail)
    await safe_delete(prompt_message)
    chat_id = message.chat.id
    is_private = message.chat.type == "private"
    temp_id = random.randint(100000, 999999)
    workdir = user_dir(chat_id, user_id, bot.id, is_private, temp_id)
    base = str(media_message.message_id)
    in_path = os.path.join(workdir, base)
    try:
        telegram_file = await bot.get_file(file_id)
        await bot.download_file(telegram_file.file_path, in_path)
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
            sent = await _send_file(message, media_type, out_path)
            await file_cache.set_by_source(
                file_id, action, detail, _file_id_of(sent, media_type)
            )
        else:
            await message.reply(EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type]))
    except Exception:
        await message.reply(EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type]))
    finally:
        cleanup(chat_id, user_id, bot.id, is_private, temp_id)
    return True
