import logging
import os
import random

from aiogram import Bot
from aiogram.types import FSInputFile, Message

from Reply import (
    CONVERT_WAIT_MSG,
    LINK_FAIL_TEXT,
    MEDIA_ANIMATION,
    MEDIA_AUDIO,
    MEDIA_AUDIO_FILE,
    MEDIA_DOC,
    MEDIA_NOTE,
    MEDIA_VIDEO,
    MODE_ANIMATION,
    MODE_NOTE,
    MODE_VOICE,
    NO_AUDIO_MSG,
    TARGET_ANIMATION,
    TARGET_NOTE,
    TARGET_VOICE,
)
from MesSA import check_is_admin, run_ffmpeg_op
from cAsh import get_mode_key, safe_delete
from cAsh_Two import AnimationSettings, FileIdCache, NoteSettings
from FFMpe import to_animation, to_note_trim, to_voice
from TrANs import cleanup, fix_format, has_formatting_chars, process_translation, user_dir

log = logging.getLogger("voicebot")

_SOURCE_NAMES = {
    "animation": MEDIA_ANIMATION,
    "video": MEDIA_VIDEO,
    "video_note": MEDIA_NOTE,
    "document": MEDIA_DOC,
    "audio": MEDIA_AUDIO_FILE,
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


def _source_name(reply) -> str:
    for attr, name in _SOURCE_NAMES.items():
        if getattr(reply, attr, None):
            return name
    return MEDIA_AUDIO


def _media_and_kind(reply) -> tuple[object, bool] | None:
    is_video = bool(
        reply.video or reply.video_note or reply.animation
        or (reply.document and reply.document.mime_type and "video" in reply.document.mime_type)
    )
    media = reply.video or reply.video_note or reply.animation or reply.document or reply.audio or reply.voice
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


def _reject_request(text: str, reply, media, is_video: bool) -> bool:
    if text == MODE_NOTE and not is_video:
        return True
    if text == MODE_ANIMATION and not is_video:
        return True
    if text == MODE_VOICE and not _voice_allowed(reply, media):
        return True
    return False


async def _send_cached_reply(message: Message, text: str, cached: str) -> None:
    if text == MODE_VOICE:
        await message.reply_audio(cached)
    else:
        await message.reply_video_note(cached)


async def _send_converted(message: Message, text: str, out_path: str, settings: dict | None) -> str | None:
    if text == MODE_ANIMATION:
        sent = await message.reply_animation(FSInputFile(out_path))
        return sent.animation.file_id
    if text == MODE_NOTE:
        sent = await message.reply_video_note(FSInputFile(out_path))
        return sent.video_note.file_id
    sent = await message.reply_voice(FSInputFile(out_path))
    return sent.voice.file_id


async def _run_conversion(message, text, in_path, out_path, settings) -> bool:
    if text == MODE_ANIMATION:
        return await run_ffmpeg_op(message, to_animation, in_path, out_path, settings)
    if text == MODE_NOTE:
        return await run_ffmpeg_op(message, to_note_trim, in_path, out_path, "0", None, settings)
    return await run_ffmpeg_op(message, to_voice, in_path, out_path) and os.path.exists(out_path)


def _out_ext(text: str) -> str:
    if text == MODE_VOICE:
        return ".ogg"
    return ".mp4"


async def handle_media_request(
    message: Message,
    bot: Bot,
    text: str,
    animation: AnimationSettings,
    note: NoteSettings,
    file_cache: FileIdCache,
) -> bool:
    reply = message.reply_to_message
    extracted = _media_and_kind(reply)
    if not extracted:
        return False
    media, is_video = extracted

    if _reject_request(text, reply, media, is_video):
        return False

    source_name = _source_name(reply)
    is_note = text == MODE_NOTE
    is_animation = text == MODE_ANIMATION
    media_file_id = media.file_id
    detail = "direct"
    mode_name = _MODE_NAMES[text]
    chat_id, user_id, mode_key = get_mode_key(message)

    if is_animation:
        settings = await animation.get(mode_key)
    elif is_note:
        settings = await note.get(mode_key)
    else:
        settings = None

    if not is_animation:
        cache_settings = None if mode_name == "voice" else settings
        cached = await file_cache.get_by_source(
            media_file_id, f"direct_{text}", detail, cache_settings, mode_name,
        )
        if cached:
            try:
                await _send_cached_reply(message, text, cached)
                return True
            except Exception:
                await file_cache.delete_by_source(
                    media_file_id, f"direct_{text}", detail, cache_settings, mode_name,
                )

    wait_text = CONVERT_WAIT_MSG.format(source_name, _TARGET_NAMES[text])
    wait_message = await message.reply(wait_text)
    is_private = message.chat.type == "private"
    temp_id = random.randint(100000, 999999)
    workdir = user_dir(chat_id, user_id, bot.id, is_private, temp_id)
    base = str(reply.message_id)
    in_path = os.path.join(workdir, base)

    try:
        telegram_file = await bot.get_file(media.file_id)
        await bot.download_file(telegram_file.file_path, in_path)

        out_path = os.path.join(workdir, f"{base}{_out_ext(text)}")
        if await _run_conversion(message, text, in_path, out_path, settings):
            file_id = await _send_converted(message, text, out_path, settings)
            cache_settings = None if mode_name == "voice" else settings
            await file_cache.set_by_source(
                media_file_id, f"direct_{text}", detail, file_id, cache_settings, mode_name,
            )
        else:
            if text == MODE_VOICE:
                await message.reply(NO_AUDIO_MSG.format(source_name))
            else:
                await message.reply(LINK_FAIL_TEXT)
    except Exception as exc:
        log.warning("media failed %s: %s", message.message_id, exc)
        await message.reply(LINK_FAIL_TEXT)
    finally:
        await safe_delete(wait_message)
        cleanup(chat_id, user_id, bot.id, is_private, temp_id)
    return True


async def handle_admin_logic(message, bot, mode_key, adt) -> bool:
    if message.chat.type not in ("group", "supergroup"):
        return True
    user_id = message.from_user.id if message.from_user else 0
    if not await check_is_admin(bot, message.chat.id, user_id):
        return False
    old_messages = await adt.get_messages(mode_key)
    if len(old_messages) >= 3:
        old = old_messages.pop(0)
        try:
            await bot.delete_message(message.chat.id, old)
        except Exception:
            pass
    await adt.save_messages(mode_key, old_messages)
    return True


async def handle_translation_logic(text, mode_key, lang_code) -> str | None:
    if has_formatting_chars(text):
        fixed_text = fix_format(text)
        if fixed_text != text:
            return fixed_text
        return None
    if not any(char.isalpha() for char in text):
        return None
    code = await lang_code.get(mode_key)
    fixed_text = await process_translation(text, code)
    if fixed_text:
        return fixed_text
    return None
