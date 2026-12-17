import asyncio
import logging
import os
import random
import time

from aiogram import Bot
from aiogram.types import (
    FSInputFile,
    InputMediaAnimation,
    InputMediaAudio,
    InputMediaDocument,
    InputMediaVideo,
    Message,
)

from Reply import (
    BUTTON_NAMES,
    LINK_FAIL_TEXT,
    LINK_FAIL_WORDS,
    PARTIAL_FAIL_MSG,
    PROGRESS_TEXT,
    WAIT_TEXT,
)
from bToN import build_specific_markup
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


async def _next_markup(btn_cycle, chat_id: int):
    index = await btn_cycle.get_index(chat_id)
    markup = build_specific_markup(index)
    await btn_cycle.advance(chat_id, len(BUTTON_NAMES))
    return markup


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
        if mode == "voice":
            if status is not None:
                markup = (
                    await _next_markup(btn_cycle, chat_id) if btn_cycle else None
                )
                await status.edit_media(
                    InputMediaAudio(media=file_id), reply_markup=markup
                )
            else:
                await (
                    message.answer_audio(file_id)
                    if use_answer
                    else message.reply_audio(file_id)
                )
        elif mode == "note":
            markup = await _next_markup(btn_cycle, chat_id) if btn_cycle else None
            await (
                message.answer_video_note(file_id, reply_markup=markup)
                if use_answer
                else message.reply_video_note(file_id, reply_markup=markup)
            )
        elif mode == "animation":
            if status is not None:
                markup = (
                    await _next_markup(btn_cycle, chat_id) if btn_cycle else None
                )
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
                markup = (
                    await _next_markup(btn_cycle, chat_id) if btn_cycle else None
                )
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
    status,
    btn_cycle,
    use_answer: bool = False,
    progress_cb=None,
) -> tuple[bool, bool, bool]:
    entry_url = entry.get("webpage_url") or entry.get("url")
    if not entry_url:
        return False, False, False
    chat_id, user_id, mode_key = get_mode_key(message)
    is_private = message.chat.type == "private"
    workdir = user_dir(chat_id, user_id, message.bot.id, is_private, temp_id)
    base = os.path.join(workdir, "src")
    cache_settings = await _settings_for(mode, mode_key, default, animation, note)
    try:
        if file_cache:
            cached = await file_cache.get(entry_url, mode, cache_settings)
            if cached:
                edited = mode in ("voice", "animation", "default")
                if await send_cached(
                    cached,
                    message,
                    mode,
                    cache_settings,
                    use_answer,
                    status,
                    btn_cycle,
                    chat_id,
                ):
                    return True, False, edited
                await file_cache.delete(entry_url, mode, cache_settings)
        if mode == "voice":
            _, in_path = await download(entry_url, base, progress_cb)
            out_path = os.path.join(workdir, "voice.ogg")
            if await run_ffmpeg_op(message, to_voice, in_path, out_path) and os.path.exists(
                out_path
            ):
                markup = await _next_markup(btn_cycle, chat_id)
                sent = await status.edit_media(
                    InputMediaAudio(media=FSInputFile(out_path)),
                    reply_markup=markup,
                )
                await file_cache.set(entry_url, mode, sent.audio.file_id, None)
                return True, False, True
            return False, True, False
        if mode == "note":
            _, in_path = await download(entry_url, base, progress_cb)
            out_path = os.path.join(workdir, "note.mp4")
            if await run_ffmpeg_op(
                message, to_note_trim, in_path, out_path, "0", None, cache_settings
            ):
                markup = await _next_markup(btn_cycle, chat_id)
                sent = await (
                    message.answer_video_note(
                        FSInputFile(out_path), reply_markup=markup
                    )
                    if use_answer
                    else message.reply_video_note(
                        FSInputFile(out_path), reply_markup=markup
                    )
                )
                await file_cache.set(
                    entry_url, mode, sent.video_note.file_id, cache_settings
                )
                return True, False, False
            return False, True, False
        if mode == "animation":
            _, in_path = await download(entry_url, base, progress_cb)
            out_path = os.path.join(workdir, "animation.mp4")
            if await run_ffmpeg_op(
                message, to_animation, in_path, out_path, cache_settings
            ) and os.path.exists(out_path):
                markup = await _next_markup(btn_cycle, chat_id)
                sent = await status.edit_media(
                    InputMediaAnimation(media=FSInputFile(out_path)),
                    reply_markup=markup,
                )
                await file_cache.set(
                    entry_url, mode, sent.animation.file_id, cache_settings
                )
                return True, False, True
            return False, True, False
        info, in_path = await download_merge(entry_url, base, progress_cb)
        if not (in_path and os.path.exists(in_path)):
            return False, False, False
        fallback = str(entry.get("id") or temp_id)
        if cache_settings.get("send_as", "document") == "video":
            markup = await _next_markup(btn_cycle, chat_id)
            sent = await status.edit_media(
                InputMediaVideo(media=FSInputFile(in_path)),
                reply_markup=markup,
            )
            if sent.video:
                await file_cache.set(
                    entry_url, "default", sent.video.file_id, cache_settings
                )
        else:
            ext = os.path.splitext(in_path)[1]
            filename = f"{make_name(info, fallback)}{ext}"
            markup = await _next_markup(btn_cycle, chat_id)
            sent = await status.edit_media(
                InputMediaDocument(
                    media=FSInputFile(in_path, filename=filename),
                    disable_content_type_detection=True,
                ),
                reply_markup=markup,
            )
            if sent.document:
                await file_cache.set(
                    entry_url, "default", sent.document.file_id, cache_settings
                )
        return True, False, True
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
    btn_cycle,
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
        status = await _send(message, use_answer, PROGRESS_TEXT.format(0))
        loop = asyncio.get_running_loop()
        _progress_hook.last_time = 0.0

        def _progress_hook(d):
            try:
                if d.get("status") != "downloading":
                    return
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                if not total:
                    return
                now = time.monotonic()
                if now - _progress_hook.last_time < 1.2:
                    return
                _progress_hook.last_time = now
                pct = int(d.get("downloaded_bytes", 0) * 100 / total)

                async def _edit():
                    try:
                        await status.edit_text(PROGRESS_TEXT.format(pct))
                    except Exception:
                        pass

                asyncio.run_coroutine_threadsafe(_edit(), loop)
            except Exception:
                pass

        failed = True
        ffmpeg_failed = 0
        status_edited = False
        try:
            entries = await get_entries(url)
            if not entries:
                raise RuntimeError("no results")
            sent_count = 0
            for entry in entries:
                sent_ok, ffmpeg_failed_entry, edited = await process_entry(
                    entry,
                    message,
                    mode,
                    random.randint(100000, 999999),
                    default,
                    animation,
                    note,
                    file_cache,
                    status,
                    btn_cycle,
                    use_answer,
                    _progress_hook,
                )
                if sent_ok:
                    sent_count += 1
                    status_edited = status_edited or edited
                elif ffmpeg_failed_entry:
                    ffmpeg_failed += 1
            if sent_count > 0:
                failed = False
        except Exception as exc:
            log.warning("link failed %s: %s", message.message_id, exc)
        finally:
            if status_edited:
                pass
            elif failed:
                await status.edit_text(
                    LINK_FAIL_TEXT.format(random.choice(LINK_FAIL_WORDS))
                )
            elif ffmpeg_failed > 0:
                await status.edit_text(PARTIAL_FAIL_MSG)
            else:
                await safe_delete(status)
    finally:
        if wait_message:
            await safe_delete(wait_message)
        queue.release(chat_id)
