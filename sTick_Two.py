from aiogram.types import FSInputFile, InputMediaAnimation

from Reply import MODE_VOICE
from bToN import next_markup, send_with_safe_markup
from cAsH_Two import safe_delete








async def _deliver_and_cache(
    message,
    wait_message,
    out_path: str,
    mode_name: str,
    media_file_id: str,
    action: str,
    detail: str,
    settings,
    file_cache,
    btn_cycle,
    chat_id: int,
) -> bool:
    markup = await next_markup(btn_cycle, chat_id)
    if mode_name == "animation":
        if getattr(wait_message, "text", None):
            sent = await send_with_safe_markup(
                wait_message.edit_media,
                InputMediaAnimation(media=FSInputFile(out_path)),
                reply_markup=markup,
            )
            edited = True
        else:
            await safe_delete(wait_message)
            sent = await send_with_safe_markup(
                message.reply_animation,
                FSInputFile(out_path),
                reply_markup=markup,
            )
            edited = False
        new_id = sent.animation.file_id
    elif mode_name == "note":
        sent = await send_with_safe_markup(
            message.reply_video_note,
            FSInputFile(out_path),
            reply_markup=markup,
        )
        new_id = sent.video_note.file_id
        edited = False
    else:
        sent = await send_with_safe_markup(
            message.reply_voice,
            FSInputFile(out_path),
            reply_markup=markup,
        )
        new_id = sent.voice.file_id
        edited = False
    await file_cache.set_by_source(
        media_file_id, action, detail, new_id, settings, mode_name
    )
    return edited


async def _run_direct_ffmpeg(
    message, in_path: str, out_path: str, is_animation: bool, is_note: bool,
    settings, source_name: str, to_animation, to_note_trim, to_voice,
    run_ffmpeg_op, link_fail_words
) -> tuple[bool, str, tuple]:
    import os, random
    if is_animation:
        ok = await run_ffmpeg_op(
            message, to_animation, in_path, out_path, settings
        ) and os.path.exists(out_path)
        return ok, "link_fail_text", (random.choice(link_fail_words),)
    if is_note:
        ok = await run_ffmpeg_op(
            message, to_note_trim, in_path, out_path, "0", None, settings
        )
        return ok, "link_fail_text", (random.choice(link_fail_words),)
    ok = await run_ffmpeg_op(
        message, to_voice, in_path, out_path
    ) and os.path.exists(out_path)
    return ok, "no_audio_msg", (source_name,)
