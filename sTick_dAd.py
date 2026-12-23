from aiogram.types import FSInputFile, InputMediaAnimation
from bToN import next_markup, send_with_safe_markup
from Reply import (
    MEDIA_ANIMATION,
    MEDIA_AUDIO,
    MEDIA_AUDIO_FILE,
    MEDIA_DOC,
    MEDIA_NOTE,
    MEDIA_VIDEO,
    MODE_ANIMATION,
    MODE_NOTE,
    MODE_VOICE,
)

_SOURCE_NAMES = {
    "animation": MEDIA_ANIMATION,
    "video": MEDIA_VIDEO,
    "video_note": MEDIA_NOTE,
    "document": MEDIA_DOC,
    "audio": MEDIA_AUDIO_FILE,
    "voice": MEDIA_AUDIO,
}

_TARGET_NAMES = {
    MODE_NOTE: MODE_NOTE,
    MODE_ANIMATION: MODE_ANIMATION,
    MODE_VOICE: MODE_VOICE,
}

_MODE_NAMES = {
    MODE_VOICE: "voice",
    MODE_NOTE: "note",
    MODE_ANIMATION: "animation",
}


def _source_name(reply) -> str:
    for attr, name in _SOURCE_NAMES.items():
        if getattr(reply, attr, None):
            return name
    return MEDIA_AUDIO


def _media_and_kind(reply) -> tuple[object, bool] | None:
    is_video = bool(
        reply.video
        or reply.video_note
        or reply.animation
        or (
            reply.document
            and reply.document.mime_type
            and "video" in reply.document.mime_type
        )
    )
    media = (
        reply.video
        or reply.video_note
        or reply.animation
        or reply.document
        or reply.audio
        or reply.voice
    )
    if not media:
        return None
    return media, is_video


def _voice_allowed(reply, media) -> bool:
    if not media or reply.animation:
        return False
    if reply.document:
        mime = reply.document.mime_type or ""
        return "video" in mime or "audio" in mime
    return True


async def _send_cached_direct(message, text: str, cached: str, btn_cycle, chat_id: int):
    markup = await next_markup(btn_cycle, chat_id)
    if text == MODE_VOICE:
        await send_with_safe_markup(message.reply_voice, cached, reply_markup=markup)
    else:
        await send_with_safe_markup(
            message.reply_video_note, cached, reply_markup=markup
        )

