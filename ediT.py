import logging
import mimetypes
import os

from aiogram import Bot
from aiogram.types import FSInputFile, Message

from Reply import EDIT_SEPARATOR_MSG

log = logging.getLogger("voicebot")
EDIT_STATE = {}

_REPLIERS = {
    "voice": lambda message, file_id: message.reply_audio(file_id),
    "note": lambda message, file_id: message.reply_video_note(file_id),
    "animation": lambda message, file_id: message.reply_animation(file_id),
    "document": lambda message, file_id: message.reply_document(file_id),
    "video": lambda message, file_id: message.reply_video(file_id),
    "audio": lambda message, file_id: message.reply_audio(file_id),
}

_FILE_ID_KEYS = {
    "voice": "audio",
    "note": "video_note",
    "animation": "animation",
    "document": "document",
    "video": "video",
    "audio": "audio",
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


def _ext_from_mime(mime_type: str | None) -> str | None:
    if not mime_type:
        return None
    return mimetypes.guess_extension(mime_type) or None


def _resolve_ext(file_name: str | None, mime_type: str | None) -> str | None:
    ext = _ext_from_name(file_name)
    if ext:
        return ext
    return _ext_from_mime(mime_type)


def _extract_media(message: Message) -> tuple[str, str, str | None] | None:
    if message.voice:
        return "voice", message.voice.file_id, ".ogg"
    if message.audio:
        return "audio", message.audio.file_id, _resolve_ext(
            message.audio.file_name, message.audio.mime_type
        )
    if message.video_note:
        return "note", message.video_note.file_id, ".mp4"
    if message.video:
        return "video", message.video.file_id, _resolve_ext(
            message.video.file_name, message.video.mime_type
        )
    if message.animation:
        return "animation", message.animation.file_id, ".mp4"
    if message.document:
        return "document", message.document.file_id, _resolve_ext(
            message.document.file_name, message.document.mime_type
        )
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
