import logging
import os
import random
import re

from aiogram import Bot
from aiogram.types import FSInputFile, Message

from Reply import EDIT_FAIL_MSG, EDIT_SEPARATOR_MSG
from cAsh import FileIdCache, safe_delete
from FFMpe import _trim
from TrANs import cleanup, user_dir

log = logging.getLogger("voicebot")
EDIT_STATE = {}


def _parse_time(value: str) -> float | None:
    microseconds = 0.0
    if "." in value:
        main_part, micro_part = value.split(".", 1)
        if not micro_part.isdigit() or int(micro_part) > 60:
            return None
        microseconds = int(micro_part) / 60.0
    else:
        main_part = value

    parts = main_part.split(":")
    if len(parts) > 3:
        return None
    try:
        numbers = [int(part) for part in parts]
    except ValueError:
        return None

    if len(numbers) == 3:
        if numbers[0] > 24 or numbers[1] > 60 or numbers[2] > 60:
            return None
        return numbers[0] * 3600 + numbers[1] * 60 + numbers[2] + microseconds
    if len(numbers) == 2:
        if numbers[0] > 60 or numbers[1] > 60:
            return None
        return numbers[0] * 60 + numbers[1] + microseconds
    if len(numbers) == 1:
        if numbers[0] > 60:
            return None
        return numbers[0] + microseconds
    return None


def _extract_media(message: Message) -> tuple[str, str, str] | None:
    if message.voice:
        return "voice", message.voice.file_id, ".ogg"
    if message.video_note:
        return "note", message.video_note.file_id, ".mp4"
    if message.video:
        ext = os.path.splitext(message.video.file_name or "")[1] or ".mp4"
        return "video", message.video.file_id, ext
    return None


def _reply_cached(message: Message, media_type: str, file_id: str):
    if media_type == "voice":
        return message.reply_audio(file_id)
    if media_type == "note":
        return message.reply_video_note(file_id)
    return message.reply_video(file_id)


def _send_file(message: Message, media_type: str, path: str):
    return _reply_cached(message, media_type, FSInputFile(path))


def _file_id_of(sent, media_type: str) -> str:
    if media_type == "voice":
        return sent.audio.file_id
    if media_type == "note":
        return sent.video_note.file_id
    return sent.video.file_id


async def set_edit_state(message: Message, bot: Bot) -> None:
    reply_message = await message.reply(EDIT_SEPARATOR_MSG)
    EDIT_STATE[message.from_user.id] = {"msg": message.reply_to_message, "prompt": reply_message}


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

        forced = {"voice": ".ogg", "note": ".mp4"}.get(media_type, src_ext)
        out_path = os.path.join(workdir, f"{base}{forced}")
        success = await _trim(in_path, out_path, start_value, end_value)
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
