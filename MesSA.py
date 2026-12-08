import logging
import os
import random

from aiogram import Bot
from aiogram.types import FSInputFile, Message

from Reply import (
    CONVERT_WAIT_MSG,
    LINK_FAIL_TEXT,
    LOADING_TEXT,
    MEDIA_AUDIO,
    MEDIA_DOC,
    MEDIA_NOTE,
    MEDIA_STICKER,
    MEDIA_VIDEO,
    MODE_NOTE,
    MODE_STICKER,
    MODE_VOICE,
    NO_AUDIO_MSG,
    TARGET_NOTE,
    TARGET_STICKER,
    TARGET_VOICE,
    WAIT_TEXT,
)
from cAsh import (
    AdtStorage,
    DefaultSettings,
    FileIdCache,
    LangCodeStorage,
    ModeStorage,
    StickerSettings,
    get_mode_key,
    queue,
    safe_delete,
)
from FFMpe import to_note_trim, to_sticker, to_voice
from TrANs import (
    cleanup,
    fix_format,
    has_formatting_chars,
    make_name,
    process_translation,
    user_dir,
)
from yTdLp import MAX_NOTE_FILESIZE, download, download_merge, get_entries

log = logging.getLogger("voicebot")


async def check_is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False


async def send_cached(file_id: str, message: Message, mode: str) -> bool:
    try:
        if mode == "voice":
            await message.reply_audio(file_id)
        elif mode == "note":
            await message.reply_video_note(file_id)
        elif mode == "sticker":
            await message.reply_animation(file_id)
        else:
            try:
                await message.reply_video(file_id)
            except Exception:
                await message.reply_document(file_id)
        return True
    except Exception as exc:
        log.warning("cached file_id failed: %s", exc)
        return False


async def _send_default(info: dict, in_path: str, message: Message, entry_url: str, file_cache: FileIdCache, cache_settings: dict, fallback: str) -> bool:
    if cache_settings.get("send_as", "document") == "video":
        sent = await message.reply_video(FSInputFile(in_path))
        if sent.video:
            await file_cache.set(entry_url, "default", sent.video.file_id, cache_settings)
    else:
        ext = os.path.splitext(in_path)[1]
        sent = await message.reply_document(
            FSInputFile(in_path, filename=f"{make_name(info, fallback)}{ext}"),
            disable_content_type_detection=True,
        )
        if sent.document:
            await file_cache.set(entry_url, "default", sent.document.file_id, cache_settings)
    return True


async def process_entry(
    entry: dict,
    message: Message,
    mode: str,
    temp_id: int,
    default: DefaultSettings,
    settings: dict | None = None,
    file_cache: FileIdCache | None = None,
) -> bool:
    entry_url = entry.get("webpage_url") or entry.get("url")
    if not entry_url:
        return False

    chat_id, user_id, mode_key = get_mode_key(message)
    is_private = message.chat.type == "private"
    workdir = user_dir(chat_id, user_id, message.bot.id, is_private, temp_id)
    base = os.path.join(workdir, "src")

    if mode == "default":
        cache_settings = await default.get(mode_key)
    else:
        cache_settings = settings

    try:
        if file_cache:
            cached = await file_cache.get(entry_url, mode, cache_settings)
            if cached:
                if await send_cached(cached, message, mode):
                    return True
                await file_cache.delete(entry_url, mode, cache_settings)

        if mode == "voice":
            _, in_path = await download(entry_url, base)
            out_path = os.path.join(workdir, "voice.ogg")
            if await to_voice(in_path, out_path) and os.path.exists(out_path):
                sent = await message.reply_voice(FSInputFile(out_path))
                if file_cache:
                    await file_cache.set(entry_url, mode, sent.voice.file_id, settings)
                return True
            return False

        if mode == "note":
            _, in_path = await download_merge(entry_url, base)
            if os.path.getsize(in_path) > MAX_NOTE_FILESIZE:
                return False
            out_path = os.path.join(workdir, "note.mp4")
            if await to_note_trim(in_path, out_path, "0"):
                sent = await message.reply_video_note(FSInputFile(out_path))
                if file_cache:
                    await file_cache.set(entry_url, mode, sent.video_note.file_id, settings)
                return True
            return False

        if mode == "sticker":
            _, in_path = await download_merge(entry_url, base)
            out_path = os.path.join(workdir, "sticker.mp4")
            if await to_sticker(in_path, out_path, settings) and os.path.exists(out_path):
                sent = await message.reply_animation(FSInputFile(out_path))
                if file_cache:
                    await file_cache.set(entry_url, mode, sent.animation.file_id, settings)
                return True
            return False

        info, in_path = await download_merge(entry_url, base)
        if not (in_path and os.path.exists(in_path)):
            return False
        if file_cache:
            fallback = str(entry.get("id") or temp_id)
            return await _send_default(info, in_path, message, entry_url, file_cache, cache_settings, fallback)
        return True
    finally:
        cleanup(chat_id, user_id, message.bot.id, is_private, temp_id)


async def process_url(
    message: Message,
    bot: Bot,
    url: str,
    mode_key: str,
    mode: str,
    sticker: StickerSettings,
    default: DefaultSettings,
    file_cache: FileIdCache,
) -> None:
    chat_id, _, _ = get_mode_key(message)
    accepted, waited = await queue.acquire(chat_id)
    if not accepted:
        return
    wait_message: Message | None = None
    try:
        if waited:
            wait_message = await message.reply(WAIT_TEXT)
        settings = await sticker.get(mode_key) if mode == "sticker" else None
        status = await message.reply(LOADING_TEXT)
        failed = True
        try:
            entries = await get_entries(url)
            if not entries:
                raise RuntimeError("no results")
            sent_count = 0
            for entry in entries:
                if await process_entry(entry, message, mode, random.randint(100000, 999999), default, settings, file_cache):
                    sent_count += 1
            if sent_count > 0:
                failed = False
        except Exception as exc:
            log.warning("link failed %s: %s", message.message_id, exc)
        finally:
            await safe_delete(status)
            if failed:
                await message.reply(LINK_FAIL_TEXT)
    finally:
        if wait_message:
            await safe_delete(wait_message)
        await queue.release(chat_id)


def _media_and_kind(reply) -> tuple[object, str, bool] | None:
    is_video = bool(
        reply.video or reply.video_note or reply.animation
        or (reply.document and reply.document.mime_type and "video" in reply.document.mime_type)
    )
    media = reply.video or reply.video_note or reply.animation or reply.document or reply.audio or reply.voice
    if not media:
        return None
    if reply.animation:
        source_name = MEDIA_STICKER
    elif reply.video:
        source_name = MEDIA_VIDEO
    elif reply.video_note:
        source_name = MEDIA_NOTE
    elif reply.document:
        source_name = MEDIA_DOC
    else:
        source_name = MEDIA_AUDIO
    return media, source_name, is_video


async def handle_media_request(message: Message, bot: Bot, text: str, sticker: StickerSettings, file_cache: FileIdCache) -> bool:
    reply = message.reply_to_message
    extracted = _media_and_kind(reply)
    if not extracted:
        return False
    media, source_name, is_video = extracted

    if text == MODE_NOTE and not is_video:
        return False
    if text == MODE_STICKER and not is_video:
        return False
    if text == MODE_VOICE and not media:
        return False

    is_note = text == MODE_NOTE
    is_sticker = text == MODE_STICKER
    media_file_id = media.file_id
    detail = "direct"

    if not is_sticker:
        cached = await file_cache.get_by_source(media_file_id, f"direct_{text}", detail)
        if cached:
            try:
                await (message.reply_audio(cached) if text == MODE_VOICE else message.reply_video_note(cached))
                return True
            except Exception:
                await file_cache.delete_by_source(media_file_id, f"direct_{text}", detail)

    if is_note:
        wait_text = CONVERT_WAIT_MSG.format(source_name, TARGET_NOTE)
    elif is_sticker:
        wait_text = CONVERT_WAIT_MSG.format(source_name, TARGET_STICKER)
    else:
        wait_text = CONVERT_WAIT_MSG.format(source_name, TARGET_VOICE)

    wait_message = await message.reply(wait_text)
    chat_id, user_id, mode_key = get_mode_key(message)
    is_private = message.chat.type == "private"
    temp_id = random.randint(100000, 999999)
    workdir = user_dir(chat_id, user_id, bot.id, is_private, temp_id)
    base = str(reply.message_id)
    in_path = os.path.join(workdir, base)

    try:
        telegram_file = await bot.get_file(media.file_id)
        await bot.download_file(telegram_file.file_path, in_path)

        if is_sticker:
            out_path = os.path.join(workdir, f"{base}.mp4")
            settings = await sticker.get(mode_key)
            if await to_sticker(in_path, out_path, settings) and os.path.exists(out_path):
                await message.reply_animation(FSInputFile(out_path))
            else:
                await message.reply(LINK_FAIL_TEXT)
        elif is_note:
            out_path = os.path.join(workdir, f"{base}.mp4")
            if await to_note_trim(in_path, out_path, "0"):
                sent = await message.reply_video_note(FSInputFile(out_path))
                await file_cache.set_by_source(media_file_id, f"direct_{text}", detail, sent.video_note.file_id)
            else:
                await message.reply(LINK_FAIL_TEXT)
        else:
            out_path = os.path.join(workdir, f"{base}.ogg")
            if await to_voice(in_path, out_path) and os.path.exists(out_path):
                sent = await message.reply_voice(FSInputFile(out_path))
                await file_cache.set_by_source(media_file_id, f"direct_{text}", detail, sent.voice.file_id)
            else:
                await message.reply(NO_AUDIO_MSG.format(source_name))
    except Exception as exc:
        log.warning("media failed %s: %s", message.message_id, exc)
        await message.reply(LINK_FAIL_TEXT)
    finally:
        await safe_delete(wait_message)
        cleanup(chat_id, user_id, bot.id, is_private, temp_id)
    return True


async def handle_admin_logic(message: Message, bot: Bot, mode_key: str, adt: AdtStorage) -> bool:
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


async def handle_translation_logic(text: str, mode_key: str, lang_code: LangCodeStorage) -> str | None:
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
