import logging

from aiogram import Bot
from aiogram.types import (
    InputMediaAnimation,
    InputMediaDocument,
    InputMediaVideo,
    Message,
)

from bToN import next_markup, send_with_safe_markup
from MesSA_dAd import render_bot_msg, send_bot_msg
from cAsH_Two import ffmpeg_queue, safe_delete
from cAsH_dAd import record_sent_msg
from cAsH_cV import AnimationSettings, DefaultSettings, NoteSettings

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
            sender = message.answer_voice if use_answer else message.reply_voice
            await send_with_safe_markup(sender, file_id, reply_markup=markup)
        elif mode == "note":
            sender = (
                message.answer_video_note
                if use_answer
                else message.reply_video_note
            )
            await send_with_safe_markup(sender, file_id, reply_markup=markup)
        elif mode == "animation":
            if status is not None:
                await send_with_safe_markup(
                    status.edit_media,
                    InputMediaAnimation(media=file_id),
                    reply_markup=markup,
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
                media_obj = (
                    InputMediaVideo(media=file_id)
                    if send_as == "video"
                    else InputMediaDocument(media=file_id)
                )
                await send_with_safe_markup(
                    status.edit_media, media_obj, reply_markup=markup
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


async def download_tg_file(bot: Bot, file_id: str, dest_path: str) -> None:
    telegram_file = await bot.get_file(file_id)
    await bot.download_file(telegram_file.file_path, dest_path)


async def download_tg_bytes(bot: Bot, file_id: str) -> bytes:
    telegram_file = await bot.get_file(file_id)
    buf = await bot.download_file(telegram_file.file_path)
    return buf.read() if hasattr(buf, "read") else bytes(buf)


async def edit_bot_msg(
    target_message,
    key: str,
    *,
    args: tuple = (),
    escape_args: bool = True,
    html_default: bool = False,
    **kwargs,
):
    entry, rendered, parse_mode = render_bot_msg(
        key, *args, escape_args=escape_args, html_default=html_default
    )
    is_text_target = bool(getattr(target_message, "text", None))
    is_text_new = not entry or entry.get("kind") == "text"
    if is_text_target and is_text_new:
        if parse_mode:
            edited = await target_message.edit_text(
                rendered, parse_mode=parse_mode, **kwargs
            )
        else:
            edited = await target_message.edit_text(rendered, **kwargs)
        record_sent_msg(target_message.chat.id, target_message.message_id, key)
        return edited
    await safe_delete(target_message)
    return await send_bot_msg(
        target_message,
        key,
        args=args,
        use_answer=True,
        escape_args=escape_args,
        html_default=html_default,
        **kwargs,
    )

