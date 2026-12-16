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
from yTdLp import download, download_merge, get_entries

log = logging.getLogger("voicebot")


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


async def send_cached(
    file_id: str, message: Message, mode: str, use_answer: bool = False
) -> bool:
    try:
        if mode == "voice":
            await (
                message.answer_audio(file_id)
                if use_answer
                else message.reply_audio(file_id)
            )
        elif mode == "note":
            await (
                message.answer_video_note(file_id)
                if use_answer
                else message.reply_video_note(file_id)
            )
        elif mode == "animation":
            await (
                message.answer_animation(file_id)
                if use_answer
                else message.reply_animation(file_id)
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


async def _send_default(
    info: dict,
    in_path: str,
    message: Message,
    entry_url: str,
    file_cache: FileIdCache,
    cache_settings: dict,
    fallback: str,
    use_answer: bool = False,
) -> bool:
    if cache_settings.get("send_as", "document") == "video":
        sent = await (
            message.answer_video(FSInputFile(in_path))
            if use_answer
            else message.reply_video(FSInputFile(in_path))
        )
        if sent.video:
            await file_cache.set(entry_url, "default", sent.video.file_id, cache_settings)
    else:
        ext = os.path.splitext(in_path)[1]
        kwargs = {"disable_content_type_detection": True}
        filename = f"{make_name(info, fallback)}{ext}"
        if use_answer:
            sent = await message.answer_document(
                FSInputFile(in_path, filename=filename), **kwargs
            )
        else:
            sent = await message.reply_document(
                FSInputFile(in_path, filename=filename), **kwargs
            )
        if sent.document:
            await file_cache.set(
                entry_url, "default", sent.document.file_id, cache_settings
            )
    return True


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


async def process_entry(
    entry,
    message,
    mode,
    temp_id,
    default,
    animation,
    note,
    file_cache,
    use_answer: bool = False,
) -> bool:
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
                if await send_cached(cached, message, mode, use_answer):
                    return True
                await file_cache.delete(entry_url, mode, cache_settings)
        if mode == "voice":
            _, in_path = await download(entry_url, base)
            out_path = os.path.join(workdir, "voice.ogg")
            if await run_ffmpeg_op(message, to_voice, in_path, out_path) and os.path.exists(
                out_path
            ):
                sent = await (
                    message.answer_voice(FSInputFile(out_path))
                    if use_answer
                    else message.reply_voice(FSInputFile(out_path))
                )
                await file_cache.set(entry_url, mode, sent.voice.file_id, None)
                return True
            return False
        if mode == "note":
            _, in_path = await download_merge(entry_url, base)
            out_path = os.path.join(workdir, "note.mp4")
            if await run_ffmpeg_op(
                message, to_note_trim, in_path, out_path, "0", None, cache_settings
            ):
                sent = await (
                    message.answer_video_note(FSInputFile(out_path))
                    if use_answer
                    else message.reply_video_note(FSInputFile(out_path))
                )
                await file_cache.set(
                    entry_url, mode, sent.video_note.file_id, cache_settings
                )
                return True
            return False
        if mode == "animation":
            _, in_path = await download_merge(entry_url, base)
            out_path = os.path.join(workdir, "animation.mp4")
            if await run_ffmpeg_op(
                message, to_animation, in_path, out_path, cache_settings
            ) and os.path.exists(out_path):
                sent = await (
                    message.answer_animation(FSInputFile(out_path))
                    if use_answer
                    else message.reply_animation(FSInputFile(out_path))
                )
                await file_cache.set(
                    entry_url, mode, sent.animation.file_id, cache_settings
                )
                return True
            return False
        info, in_path = await download_merge(entry_url, base)
        if not (in_path and os.path.exists(in_path)):
            return False
        fallback = str(entry.get("id") or temp_id)
        return await _send_default(
            info, in_path, message, entry_url, file_cache, cache_settings, fallback, use_answer
        )
    finally:
        cleanup(chat_id, user_id, message.bot.id, is_private, temp_id)


async def process_url(
    message,
    bot,
    url,
    mode_key,
    mode,
    animation,
    note,
    default,
    file_cache,
    use_answer: bool = False,
) -> None:
    chat_id, _, _ = get_mode_key(message)
    accepted, waited = await queue.acquire(chat_id)
    if not accepted:
        return
    wait_message: Message | None = None
    try:
        if waited:
            wait_message = await _send(message, use_answer, WAIT_TEXT)
        status = await _send(message, use_answer, LOADING_TEXT)
        failed = True
        try:
            entries = await get_entries(url)
            if not entries:
                raise RuntimeError("no results")
            sent_count = 0
            for entry in entries:
                if await process_entry(
                    entry,
                    message,
                    mode,
                    random.randint(100000, 999999),
                    default,
                    animation,
                    note,
                    file_cache,
                    use_answer,
                ):
                    sent_count += 1
            if sent_count > 0:
                failed = False
        except Exception as exc:
            log.warning("link failed %s: %s", message.message_id, exc)
        finally:
            await safe_delete(status)
            if failed:
                await _send(message, use_answer, LINK_FAIL_TEXT)
    finally:
        if wait_message:
            await safe_delete(wait_message)
        await queue.release(chat_id)
