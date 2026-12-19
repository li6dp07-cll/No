import logging

from aiogram import Bot
from aiogram.types import (
    InputMediaAnimation,
    InputMediaDocument,
    InputMediaVideo,
    Message,
)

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
    TARGET_ANIMATION,
    TARGET_NOTE,
    TARGET_VOICE,
)
from bToN import next_markup
from cAsh import ffmpeg_queue
from cAsh_Two import AnimationSettings, DefaultSettings, NoteSettings

log = logging.getLogger("voicebot")

_SOURCE_NAMES = {
    "animation": MEDIA_ANIMATION,
    "video": MEDIA_VIDEO,
    "video_note": MEDIA_NOTE,
    "document": MEDIA_DOC,
    "audio": MEDIA_AUDIO_FILE,
    "voice": MEDIA_AUDIO,
}
_TARGET_NAMES = {
    MODE_NOTE: TARGET_NOTE,
    MODE_ANIMATION: TARGET_ANIMATION,
    MODE_VOICE: TARGET_VOICE,
}
_MODE_NAMES = {
    MODE_VOICE: "voice",
    MODE_NOTE: "note",
    MODE_ANIMATION: "animation",
}


async def check_is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False


def ffmpeg_key(message):
    if message.chat.type == "private":
        return ("private", message.from_user.id if message.from_user else 0)
    return ("group", message.chat.id)


async def run_ffmpeg_op(message, func, *args, **kwargs):
    key = ffmpeg_key(message)
    await ffmpeg_queue.acquire(key)
    try:
        return await func(*args, **kwargs)
    finally:
        ffmpeg_queue.release(key)


async def _send(message, use_answer, text=None, **kwargs):
    if use_answer:
        return await message.answer(text, **kwargs)
    return await message.reply(text, **kwargs)


async def _settings_for(
    mode: str,
    mode_key: str,
    default: DefaultSettings,
    animation: AnimationSettings,
    note: NoteSettings,
) -> dict | None:
    if mode == "default":
        return await default.get(mode_key)
    if mode == "animation":
        return await animation.get(mode_key)
    if mode == "note":
        return await note.get(mode_key)
    return None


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


async def send_cached(
    file_id: str,
    message: Message,
    mode: str,
    cache_settings: dict | None = None,
    use_answer: bool = False,
    status=None,
    btn_cycle=None,
    chat_id: int = 0,
) -> bool:
    try:
        markup = await next_markup(btn_cycle, chat_id) if btn_cycle else None
        if mode == "voice":
            await (
                message.answer_voice(file_id, reply_markup=markup)
                if use_answer
                else message.reply_voice(file_id, reply_markup=markup)
            )
        elif mode == "note":
            await (
                message.answer_video_note(file_id, reply_markup=markup)
                if use_answer
                else message.reply_video_note(file_id, reply_markup=markup)
            )
        elif mode == "animation":
            if status is not None:
                await status.edit_media(
                    InputMediaAnimation(media=file_id), reply_markup=markup
                )
            else:
                await (
                    message.answer_animation(file_id)
                    if use_answer
                    else message.reply_animation(file_id)
                )
        else:
            send_as = (cache_settings or {}).get("send_as", "document")
            if status is not None:
                if send_as == "video":
                    await status.edit_media(
                        InputMediaVideo(media=file_id), reply_markup=markup
                    )
                else:
                    await status.edit_media(
                        InputMediaDocument(media=file_id), reply_markup=markup
                    )
            else:
                try:
                    await (
                        message.answer_video(file_id)
                        if use_answer
                        else message.reply_video(file_id)
                    )
                except Exception:
                    await (
                        message.answer_document(file_id)
                        if use_answer
                        else message.reply_document(file_id)
                    )
        return True
    except Exception as exc:
        log.warning("cached file_id failed: %s", exc)
        return False
