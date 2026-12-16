import logging
import os
import random
import re

from aiogram import Bot
from aiogram.types import Message

from Reply import EDIT_FAIL_MSG, EDIT_SEPARATOR_MSG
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


def _parse_segments(text_value: str) -> tuple[str, str] | None:
    clean_text = re.sub(r"[/\-]", " ", text_value)
    segments = [segment for segment in clean_text.split() if segment]

    if len(segments) == 1:
        end_value = segments[0].strip()
        if _parse_time(end_value) is None:
            return None
        return "0", end_value

    if len(segments) == 2:
        if "/" in text_value or "-" in text_value:
            if not re.search(r"\s[/\-]\s", text_value):
                return None
        start_value, end_value = segments[0].strip(), segments[1].strip()
        if _parse_time(start_value) is None or _parse_time(end_value) is None:
            return None
        return start_value, end_value

    return None


def _trim_func_for(media_type: str, src_ext: str | None):
    if media_type == "voice":
        return _trim_voice_reencode
    if media_type in ("note", "animation"):
        return _trim_reencode
    return _trim


async def _handle_cached_edit(message, media_type, cached, prompt_message) -> bool:
    try:
        await _reply_cached(message, media_type, cached)
        await safe_delete(prompt_message)
        return True
    except Exception:
        return False


async def handle_pending_edit(message: Message, bot: Bot, file_cache: FileIdCache) -> bool:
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
        await message.reply(EDIT_FAIL_MSG)
        return True

    parsed = _parse_segments(message.text.strip())
    if parsed is None:
        await message.reply(EDIT_SEPARATOR_MSG)
        return True
    start_value, end_value = parsed

    detail = f"{start_value}:{end_value}"
    action = f"edit_{media_type}"
    cached = await file_cache.get_by_source(file_id, action, detail)
    if cached:
        if await _handle_cached_edit(message, media_type, cached, prompt_message):
            return True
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
        trim_func = _trim_func_for(media_type, src_ext)
        success = await run_ffmpeg_op(message, trim_func, in_path, out_path, start_value, end_value)
        if success:
            sent = await _send_file(message, media_type, out_path)
            await file_cache.set_by_source(file_id, action, detail, _file_id_of(sent, media_type))
        else:
            await message.reply(EDIT_FAIL_MSG)
    except Exception:
        await message.reply(EDIT_FAIL_MSG)
    finally:
        cleanup(chat_id, user_id, bot.id, is_private, temp_id)
    return True
