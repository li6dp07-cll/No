import os

from aiogram.types import (
    FSInputFile,
    InputMediaAnimation,
    InputMediaDocument,
    InputMediaVideo,
)

from FFMpe import to_animation, to_note_trim, to_voice
from MesSA_Two import _settings_for, run_ffmpeg_op, send_cached
from TrANs import cleanup, user_dir
from TrANs_Two import make_name
from bToN import next_markup, send_with_safe_markup
from cAsH_Two import get_mode_key, safe_delete
from yTdLp import download, download_audio, download_merge


async def _send_status_media(
    status, message, media_obj, markup, use_answer: bool, fallback_fn, fallback_arg
):
    if getattr(status, "text", None):
        return await send_with_safe_markup(
            status.edit_media, media_obj, reply_markup=markup
        )
    await safe_delete(status)
    return await send_with_safe_markup(
        fallback_fn, fallback_arg, reply_markup=markup
    )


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
) -> tuple[bool, bool, bool]:
    entry_url = entry.get("webpage_url") or entry.get("url")
    if not entry_url:
        return False, False, False
    chat_id, user_id, mode_key = get_mode_key(message)
    workdir = user_dir(user_id, temp_id)
    base = os.path.join(workdir, "src")
    cache_settings = await _settings_for(mode, mode_key, default, animation, note)
    try:
        if file_cache:
            cached = await file_cache.get(entry_url, mode, cache_settings)
            if cached:
                edited = mode in ("animation", "default")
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
            _, in_path = await download_audio(entry_url, base)
            out_path = os.path.join(workdir, "voice.ogg")
            if await run_ffmpeg_op(
                message, to_voice, in_path, out_path
            ) and os.path.exists(out_path):
                markup = await next_markup(btn_cycle, chat_id)
                sender = (
                    message.answer_voice if use_answer else message.reply_voice
                )
                sent = await send_with_safe_markup(
                    sender, FSInputFile(out_path), reply_markup=markup
                )
                if sent and sent.voice:
                    await file_cache.set(entry_url, mode, sent.voice.file_id, None)
                return True, False, False
            return False, True, False
        if mode == "note":
            _, in_path = await download(entry_url, base)
            out_path = os.path.join(workdir, "note.mp4")
            if await run_ffmpeg_op(
                message, to_note_trim, in_path, out_path, "0", None, cache_settings
            ):
                markup = await next_markup(btn_cycle, chat_id)
                sender = (
                    message.answer_video_note
                    if use_answer
                    else message.reply_video_note
                )
                sent = await send_with_safe_markup(
                    sender, FSInputFile(out_path), reply_markup=markup
                )
                if sent and sent.video_note:
                    await file_cache.set(
                        entry_url, mode, sent.video_note.file_id, cache_settings
                    )
                return True, False, False
            return False, True, False
        if mode == "animation":
            _, in_path = await download(entry_url, base)
            out_path = os.path.join(workdir, "animation.mp4")
            if await run_ffmpeg_op(
                message, to_animation, in_path, out_path, cache_settings
            ) and os.path.exists(out_path):
                markup = await next_markup(btn_cycle, chat_id)
                file_obj = FSInputFile(out_path)
                sent = await _send_status_media(
                    status,
                    message,
                    InputMediaAnimation(media=file_obj),
                    markup,
                    use_answer,
                    message.answer_animation if use_answer else message.reply_animation,
                    file_obj,
                )
                if sent and sent.animation:
                    await file_cache.set(
                        entry_url, mode, sent.animation.file_id, cache_settings
                    )
                return True, False, True
            return False, True, False
        info, in_path = await download_merge(entry_url, base)
        if not (in_path and os.path.exists(in_path)):
            return False, False, False
        fallback = str(entry.get("id") or temp_id)
        if cache_settings.get("send_as", "document") == "video":
            markup = await next_markup(btn_cycle, chat_id)
            file_obj = FSInputFile(in_path)
            sent = await _send_status_media(
                status,
                message,
                InputMediaVideo(media=file_obj),
                markup,
                use_answer,
                message.answer_video if use_answer else message.reply_video,
                file_obj,
            )
            if sent and sent.video:
                await file_cache.set(
                    entry_url, "default", sent.video.file_id, cache_settings
                )
        else:
            ext = os.path.splitext(in_path)[1]
            filename = f"{make_name(info, fallback)}{ext}"
            markup = await next_markup(btn_cycle, chat_id)
            file_obj = FSInputFile(in_path, filename=filename)
            sent = await _send_status_media(
                status,
                message,
                InputMediaDocument(
                    media=file_obj,
                    disable_content_type_detection=True,
                ),
                markup,
                use_answer,
                message.answer_document if use_answer else message.reply_document,
                file_obj,
            )
            if sent and sent.document:
                await file_cache.set(
                    entry_url, "default", sent.document.file_id, cache_settings
                )
        return True, False, True
    finally:
        cleanup(user_id, temp_id)
