import logging
import os
import random

from aiogram import Bot
from aiogram.types import (
    FSInputFile,
    InputMediaAnimation,
    InputMediaVoiceNote,
    Message,
)

from Reply import (
    BUTTON_NAMES,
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
from bToN import build_specific_markup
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


async def _next_markup(btn_cycle, chat_id: int):
    index = await btn_cycle.get_index(chat_id)
    markup = build_specific_markup(index)
    await btn_cycle.advance(chat_id, len(BUTTON_NAMES))
    return markup


async def handle_media_request(
    message: Message,
    bot: Bot,
    text: str,
    animation: AnimationSettings,
    note: NoteSettings,
    file_cache: FileIdCache,
    btn_cycle,
) -> bool:
    reply = message.reply_to_message
    extracted = _media_and_kind(reply)
    if not extracted:
        return False
    media, is_video = extracted
    source_name = _source_name(reply)
    if text == MODE_NOTE and not is_video:
        return False
    if text == MODE_ANIMATION and not is_video:
        return False
    if text == MODE_VOICE and not _voice_allowed(reply, media):
        return False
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
    wait_text = CONVERT_WAIT_MSG.format(source_name, _TARGET_NAMES[text])
    wait_message = await message.reply(wait_text)
    is_private = message.chat.type == "private"
    temp_id = random.randint(100000, 999999)
    workdir = user_dir(chat_id, user_id, bot.id, is_private, temp_id)
    base = str(reply.message_id)
    in_path = os.path.join(workdir, base)
    edited = False
    try:
        if not is_animation:
            cached = await file_cache.get_by_source(
                media_file_id,
                f"direct_{text}",
                detail,
                None if mode_name == "voice" else settings,
                mode_name,
            )
            if cached:
                if text == MODE_VOICE:
                    markup = await _next_markup(btn_cycle, chat_id)
                    sent = await wait_message.edit_media(
                        InputMediaVoiceNote(media=cached),
                        reply_markup=markup,
                    )
                    edited = True
                    return True
                else:
                    markup = await _next_markup(btn_cycle, chat_id)
                    sent = await message.reply_video_note(
                        cached, reply_markup=markup
                    )
                    await safe_delete(wait_message)
                    return True
        telegram_file = await bot.get_file(media.file_id)
        await bot.download_file(telegram_file.file_path, in_path)
        if is_animation:
            out_path = os.path.join(workdir, f"{base}.mp4")
            if await run_ffmpeg_op(
                message, to_animation, in_path, out_path, settings
            ) and os.path.exists(out_path):
                markup = await _next_markup(btn_cycle, chat_id)
                sent = await wait_message.edit_media(
                    InputMediaAnimation(media=FSInputFile(out_path)),
                    reply_markup=markup,
                )
                edited = True
                await file_cache.set_by_source(
                    media_file_id,
                    f"direct_{text}",
                    detail,
                    sent.animation.file_id,
                    settings,
                    mode_name,
                )
            else:
                await wait_message.edit_text(LINK_FAIL_TEXT)
                edited = True
        elif is_note:
            out_path = os.path.join(workdir, f"{base}.mp4")
            if await run_ffmpeg_op(
                message, to_note_trim, in_path, out_path, "0", None, settings
            ):
                markup = await _next_markup(btn_cycle, chat_id)
                sent = await message.reply_video_note(
                    FSInputFile(out_path), reply_markup=markup
                )
                await file_cache.set_by_source(
                    media_file_id,
                    f"direct_{text}",
                    detail,
                    sent.video_note.file_id,
                    settings,
                    mode_name,
                )
            else:
                await wait_message.edit_text(LINK_FAIL_TEXT)
                edited = True
        else:
            out_path = os.path.join(workdir, f"{base}.ogg")
            if await run_ffmpeg_op(message, to_voice, in_path, out_path) and os.path.exists(
                out_path
            ):
                markup = await _next_markup(btn_cycle, chat_id)
                sent = await wait_message.edit_media(
                    InputMediaVoiceNote(media=FSInputFile(out_path)),
                    reply_markup=markup,
                )
                edited = True
                await file_cache.set_by_source(
                    media_file_id,
                    f"direct_{text}",
                    detail,
                    sent.voice.file_id,
                    None,
                    mode_name,
                )
            else:
                await wait_message.edit_text(NO_AUDIO_MSG.format(source_name))
                edited = True
    except Exception as exc:
        log.warning("media failed %s: %s", message.message_id, exc)
        if not edited:
            await wait_message.edit_text(LINK_FAIL_TEXT)
            edited = True
    finally:
        if not edited:
            await safe_delete(wait_message)
        cleanup(chat_id, user_id, bot.id, is_private, temp_id)
    return True


async def handle_admin_logic(message, bot, mode_key, adt) -> bool:
    if message.chat.type in ("group", "supergroup"):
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
    elif any(char.isalpha() for char in text):
        code = await lang_code.get(mode_key)
        fixed_text = await process_translation(text, code)
        if fixed_text:
            return fixed_text
    return None