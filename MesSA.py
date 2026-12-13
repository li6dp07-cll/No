import logging
import os
import random

from aiogram import Bot
from aiogram.types import FSInputFile, Message

from Reply import LINK_FAIL_TEXT, LOADING_TEXT, WAIT_TEXT
from cAsh import ffmpeg_queue, get_mode_key, queue, safe_delete
from cAsh_Two import AnimationSettings, DefaultSettings, FileIdCache, NoteSettings
from FFMpe import to_animation, to_note_trim, to_voice
from TrANs import cleanup, make_name, user_dir
from yTdLp import download, download_merge, download_video, get_entries

log = logging.getLogger("voicebot")

_MEDIA_METHODS = {
    "voice": ("reply_voice", "answer_voice"),
    "video_note": ("reply_video_note", "answer_video_note"),
    "animation": ("reply_animation", "answer_animation"),
    "video": ("reply_video", "answer_video"),
    "document": ("reply_document", "answer_document"),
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


async def _media(message, clean, kind, *args, **kwargs):
    reply_name, answer_name = _MEDIA_METHODS[kind]
    method = getattr(message, answer_name if clean else reply_name)
    return await method(*args, **kwargs)


async def send_cached(file_id: str, message: Message, mode: str, clean: bool = False) -> bool:
    try:
        if mode == "voice":
            await _media(message, clean, "voice", file_id)
        elif mode == "note":
            await _media(message, clean, "video_note", file_id)
        elif mode == "animation":
            await _media(message, clean, "animation", file_id)
        else:
            try:
                await _media(message, clean, "video", file_id)
            except Exception:
                await _media(message, clean, "document", file_id)
        return True
    except Exception as exc:
        log.warning("cached file_id failed: %s", exc)
        return False


async def _send_default(info: dict, in_path: str, message: Message, entry_url: str, file_cache: FileIdCache, cache_settings: dict, fallback: str, clean: bool = False) -> bool:
    if cache_settings.get("send_as", "document") == "video":
        sent = await _media(message, clean, "video", FSInputFile(in_path))
        if sent.video:
            await file_cache.set(entry_url, "default", sent.video.file_id, cache_settings)
    else:
        ext = os.path.splitext(in_path)[1]
        sent = await _media(
            message, clean, "document",
            FSInputFile(in_path, filename=f"{make_name(info, fallback)}{ext}"),
        )
        if sent.document:
            await file_cache.set(entry_url, "default", sent.document.file_id, cache_settings)
    return True


async def _settings_for(mode: str, mode_key: str, default: DefaultSettings, animation: AnimationSettings, note: NoteSettings) -> dict | None:
    if mode == "default":
        return await default.get(mode_key)
    if mode == "animation":
        return await animation.get(mode_key)
    if mode == "note":
        return await note.get(mode_key)
    return None


async def process_entry(entry, message, mode, temp_id, default, animation, note, file_cache, clean=False) -> bool:
    entry_url = entry.get("webpage_url") or entry.get("url")
    if not entry_url:
        return False

    chat_id, user_id, mode_key = get_mode_key(message)
    is_private = message.chat.type == "private"
    workdir = user_dir(chat_id, user_id, message.bot.id, is_private, temp_id)
    base = os.path.join(workdir, "src")
    cache_settings = await _settings_for(mode, mode_key, default, animation, note)

    try:
        if file_cache:
            cached = await file_cache.get(entry_url, mode, cache_settings)
            if cached:
                if await send_cached(cached, message, mode, clean):
                    return True
                await file_cache.delete(entry_url, mode, cache_settings)

        if mode == "voice":
            _, in_path = await download(entry_url, base)
            out_path = os.path.join(workdir, "voice.ogg")
            if await run_ffmpeg_op(message, to_voice, in_path, out_path) and os.path.exists(out_path):
                sent = await _media(message, clean, "voice", FSInputFile(out_path))
                await file_cache.set(entry_url, mode, sent.voice.file_id, None)
                return True
            return False

        if mode == "note":
            _, in_path = await download_merge(entry_url, base)
            out_path = os.path.join(workdir, "note.mp4")
            if await run_ffmpeg_op(message, to_note_trim, in_path, out_path, "0", None, cache_settings):
                sent = await _media(message, clean, "video_note", FSInputFile(out_path))
                await file_cache.set(entry_url, mode, sent.video_note.file_id, cache_settings)
                return True
            return False

        if mode == "animation":
            _, in_path = await download_video(entry_url, base)
            out_path = os.path.join(workdir, "animation.mp4")
            if await run_ffmpeg_op(message, to_animation, in_path, out_path, cache_settings) and os.path.exists(out_path):
                sent = await _media(message, clean, "animation", FSInputFile(out_path))
                await file_cache.set(entry_url, mode, sent.animation.file_id, cache_settings)
                return True
            return False

        info, in_path = await download_merge(entry_url, base)
        if not (in_path and os.path.exists(in_path)):
            return False
        fallback = str(entry.get("id") or temp_id)
        return await _send_default(info, in_path, message, entry_url, file_cache, cache_settings, fallback, clean)
    finally:
        cleanup(chat_id, user_id, message.bot.id, is_private, temp_id)


async def process_url(message, bot, url, mode_key, mode, animation, note, default, file_cache, clean=False) -> None:
    chat_id, _, _ = get_mode_key(message)
    accepted, waited = await queue.acquire(chat_id)
    if not accepted:
        return
    send_text = message.answer if clean else message.reply
    wait_message = None
    status = None
    try:
        if waited:
            wait_message = await send_text(WAIT_TEXT)
        status = await send_text(LOADING_TEXT)
        failed = True
        try:
            entries = await get_entries(url)
            if not entries:
                raise RuntimeError("no results")
            sent_count = 0
            for entry in entries:
                if await process_entry(entry, message, mode, random.randint(100000, 999999), default, animation, note, file_cache, clean):
                    sent_count += 1
            if sent_count > 0:
                failed = False
        except Exception as exc:
            log.warning("link failed %s: %s", message.message_id, exc)
        finally:
            if status:
                if failed:
                    await status.edit_text(LINK_FAIL_TEXT)
                else:
                    await safe_delete(status)
    finally:
        if wait_message:
            await safe_delete(wait_message)
        await queue.release(chat_id)