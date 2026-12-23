import logging
import os
import random

from aiogram import Bot
from aiogram.types import Message

from FFMpe import to_animation, to_note_trim, to_voice
from MesSA_Two import download_tg_file, run_ffmpeg_op
from MesSA_dAd import edit_bot_msg, send_bot_msg
from Reply import LINK_FAIL_WORDS, MODE_ANIMATION, MODE_NOTE, MODE_VOICE
from TrANs import cleanup, user_dir
from cAsH import FileIdCache
from cAsH_Two import get_mode_key, safe_delete
from cAsH_cV import AnimationSettings, NoteSettings
from sTick_Two import (
    _deliver_and_cache,
    _media_and_kind,
    _send_cached_direct,
    _voice_allowed,
)
from sTick_dAd import _MODE_NAMES, _TARGET_NAMES, _source_name

log = logging.getLogger("voicebot")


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
    if text in (MODE_NOTE, MODE_ANIMATION) and not is_video:
        return False
    if text == MODE_VOICE and not _voice_allowed(reply, media):
        return False
    is_note = text == MODE_NOTE
    is_animation = text == MODE_ANIMATION
    media_file_id = media.file_id
    action = f"direct_{text}"
    detail = "direct"
    mode_name = _MODE_NAMES[text]
    chat_id, user_id, mode_key = get_mode_key(message)
    if is_animation:
        settings = await animation.get(mode_key)
    elif is_note:
        settings = await note.get(mode_key)
    else:
        settings = None
    wait_message = await send_bot_msg(
        message, "convert_wait_msg", args=(source_name, _TARGET_NAMES[text])
    )
    temp_id = random.randint(100000, 999999)
    workdir = user_dir(user_id, temp_id)
    base = str(reply.message_id)
    in_path = os.path.join(workdir, base)
    edited = False
    try:
        if not is_animation:
            cached = await file_cache.get_by_source(
                media_file_id,
                action,
                detail,
                None if mode_name == "voice" else settings,
                mode_name,
            )
            if cached:
                await _send_cached_direct(message, text, cached, btn_cycle, chat_id)
                await safe_delete(wait_message)
                return True
        await download_tg_file(bot, media.file_id, in_path)
        ext = "mp4" if (is_animation or is_note) else "ogg"
        out_path = os.path.join(workdir, f"{base}.{ext}")
        if is_animation:
            ok = await run_ffmpeg_op(
                message, to_animation, in_path, out_path, settings
            ) and os.path.exists(out_path)
            fail_key = "link_fail_text"
            fail_args = (random.choice(LINK_FAIL_WORDS),)
        elif is_note:
            ok = await run_ffmpeg_op(
                message, to_note_trim, in_path, out_path, "0", None, settings
            )
            fail_key = "link_fail_text"
            fail_args = (random.choice(LINK_FAIL_WORDS),)
        else:
            ok = await run_ffmpeg_op(
                message, to_voice, in_path, out_path
            ) and os.path.exists(out_path)
            fail_key = "no_audio_msg"
            fail_args = (source_name,)
        if ok:
            edited = await _deliver_and_cache(
                message,
                wait_message,
                out_path,
                mode_name,
                media_file_id,
                action,
                detail,
                settings,
                file_cache,
                btn_cycle,
                chat_id,
            )
        else:
            await edit_bot_msg(wait_message, fail_key, args=fail_args)
            edited = True
    except Exception as exc:
        log.warning("media failed %s: %s", message.message_id, exc)
        if not edited:
            await edit_bot_msg(
                wait_message,
                "link_fail_text",
                args=(random.choice(LINK_FAIL_WORDS),),
            )
            edited = True
    finally:
        if not edited:
            await safe_delete(wait_message)
        cleanup(user_id, temp_id)
    return True
