import os
import re

from aiogram.types import Message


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


def _parse_edit_range(text: str) -> tuple[str, str] | None:
    clean_text = re.sub(r"[/\-]", " ", text.strip())
    segments = [segment for segment in clean_text.split() if segment]
    if len(segments) == 1:
        start_value, end_value = "0", segments[0].strip()
    elif len(segments) == 2:
        start_value, end_value = segments[0].strip(), segments[1].strip()
    else:
        return None
    if _parse_time(start_value) is None or _parse_time(end_value) is None:
        return None
    return start_value, end_value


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
    if message.audio:
        return "audio", message.audio.file_id, _ext_from_name(message.audio.file_name)
    if message.document:
        return (
            "document",
            message.document.file_id,
            _ext_from_name(message.document.file_name),
        )
    return None
