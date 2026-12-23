import logging
import random

from aiogram.types import Message

from MesSA import process_entry
from MesSA_Two import check_is_admin
from MesSA_dAd import _dispatch_media_call, render_bot_msg, send_bot_msg
from MesSA_Two import edit_bot_msg
from cAsH_dAd import record_sent_msg
from Reply import LINK_FAIL_WORDS
from TrANs_cV import fix_format, has_formatting_chars
from TrANs_dAd import process_translation
from cAsH_Two import get_mode_key, queue, safe_delete
from yTdLp import get_entries

log = logging.getLogger("voicebot")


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
            wait_message = await send_bot_msg(
                message, "wait_text", use_answer=use_answer
            )
        status = await send_bot_msg(
            message, "progress_text", use_answer=use_answer
        )
        first_fail = None
        status_edited = False
        try:
            entries = await get_entries(url)
            if not entries:
                raise RuntimeError("no results")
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
                )
                if sent_ok:
                    status_edited = status_edited or edited
                elif ffmpeg_failed_entry:
                    if first_fail is None:
                        first_fail = "ffmpeg"
        except Exception as exc:
            log.warning("link failed %s: %s", message.message_id, exc)
            if first_fail is None:
                first_fail = "download"
        finally:
            if status_edited:
                pass
            elif first_fail == "download":
                try:
                    await edit_bot_msg(
                        status,
                        "link_fail_text",
                        args=(random.choice(LINK_FAIL_WORDS),),
                    )
                except Exception:
                    await safe_delete(status)
            elif first_fail == "ffmpeg":
                try:
                    await edit_bot_msg(status, "partial_fail_msg")
                except Exception:
                    await safe_delete(status)
            else:
                await safe_delete(status)
    finally:
        if wait_message:
            await safe_delete(wait_message)
        queue.release(chat_id)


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


async def send_bot_msg_to_chat(
    bot,
    chat_id: int,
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
    if entry and entry.get("kind") != "text":
        sender_map = {
            k: (lambda fid, _fn=getattr(bot, f"send_{k}"), **kw: _fn(chat_id, fid, **kw))
            for k in (
                "sticker",
                "video_note",
                "voice",
                "audio",
                "document",
                "animation",
                "video",
                "photo",
            )
        }
        sent = await _dispatch_media_call(
            sender_map, entry, rendered, parse_mode, kwargs
        )
    elif parse_mode:
        sent = await bot.send_message(
            chat_id, rendered, parse_mode=parse_mode, **kwargs
        )
    else:
        sent = await bot.send_message(chat_id, rendered, **kwargs)
    if sent:
        record_sent_msg(chat_id, sent.message_id, key)
    return sent

