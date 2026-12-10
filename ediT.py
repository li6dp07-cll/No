import logging
import os
import random
import re

from aiogram import Bot
from aiogram.types import FSInputFile, Message

from Reply import EDIT_FAIL_MSG, EDIT_SEPARATOR_MSG
from cAsh import safe_delete
from cAsh_Two import FileIdCache
from FFMpe import _trim
from MesSA import run_ffmpeg_op
from TrANs import cleanup, user_dir

log = logging.getLogger("voicebot")
EDIT_STATE = {}

_REPLIERS = {
    "voice": lambda message, file_id: message.reply_audio(file_id),
    "note": lambda message, file_id: message.reply_video_note(file_id),
    "animation": lambda message, file_id: message.reply_animation(file_id),
    "document": lambda message, file_id: message.reply_document(file_id),
    "video": lambda message, file_id: message.reply_video(file_id),
}

_FILE_ID_KEYS = {
    "voice": "audio",
    "note": "video_note",
    "animation": "animation",
    "document": "document",
    "video": "video",
}

_FORCED_EXT = {"voice": ".ogg", "note": ".mp4", "animation": ".mp4"}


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


def _ext_from_name(name: str | None) -> str | None:
    if not name:
        return None
    return os.path.splitext(name)[1] or None


def _extract_media(message: Message) -> tuple[str, str, str | None] | None:
    if message.voice:
        return "voice", message.voice.file_id, ".ogg"
    if message.video_note:
        return "note", message.video_note.file_id, ".mp4"
    if message.video:
        return "video", message.video.file_id, _ext_from_name(message.video.file_name)
    if message.animation:
        return "animation", message.animation.file_id, ".mp4"
    if message.document:
        return "document", message.document.file_id, _ext_from_name(message.document.file_name)
    return None


def _reply_cached(message: Message, media_type: str, file_id: str):
    return _REPLIERS[media_type](message, file_id)


def _send_file(message: Message, media_type: str, path: str):
    return _reply_cached(message, media_type, FSInputFile(path))


def _file_id_of(sent, media_type: str) -> str:
    return getattr(sent, _FILE_ID_KEYS[media_type]).file_id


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

    if src_ext is None and media_type in ("video", "document"):
        await message.reply(EDIT_FAIL_MSG)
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
        success = await run_ffmpeg_op(message, _trim, in_path, out_path, start_value, end_value)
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
