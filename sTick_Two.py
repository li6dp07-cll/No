from aiogram.types import FSInputFile, InputMediaAnimation

from Reply import MODE_VOICE
from bToN import next_markup, send_with_safe_markup
from cAsH_Two import safe_delete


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
