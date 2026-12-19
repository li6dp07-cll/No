import logging
import os
import random
import re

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
    EDIT_FAIL_MSG,
    MEDIA_ANIMATION,
    MEDIA_AUDIO,
    MEDIA_AUDIO_FILE,
    MEDIA_DOC,
    MEDIA_NOTE,
    MEDIA_VIDEO,
)
from bToN import next_markup
from cAsh import safe_delete
from cAsh_cV import FileIdCache
from FFMpe import _trim, _trim_reencode, _trim_voice_reencode
from MesSA_cV import run_ffmpeg_op
from TrANs import cleanup, user_dir
from ediT import (
    EDIT_STATE,
    _FORCED_EXT,
    _extract_media,
    _file_id_of,
    _parse_time,
    _reply_cached,
    _send_file,
)

log = logging.getLogger("voicebot")

_MEDIA_NAMES = {
    "voice": MEDIA_AUDIO,
    "note": MEDIA_NOTE,
    "animation": MEDIA_ANIMATION,
    "video": MEDIA_VIDEO,
    "document": MEDIA_DOC,
    "audio": MEDIA_AUDIO_FILE,
}

_EDIT_MEDIA_BUILDERS = {
    "animation": InputMediaAnimation,
    "video": InputMediaVideo,
    "audio": InputMediaAudio,
    "document": InputMediaDocument,
}


def _parse_edit_range(text: str) -> tuple[str, str] | None:
    clean_text = re.sub(r"[/\-]", " ", text.strip())
    segments = [segment for segment in clean_text.split() if segment]
    if len(segments) == 1:
        start_value, end_value = "0", segments[0].strip()
    elif len(segments) == 2:
        start_value, end_value = segments[0].strip(), segments[1].strip()
    else:
        return None
    if _parse_time(start_value) is None or _parse_time(end_value) is None:
        return None
    return start_value, end_value


async def _edit_prompt_media(prompt_message, media_type: str, media, markup):
    return await prompt_message.edit_media(
        _EDIT_MEDIA_BUILDERS[media_type](media=media),
        reply_markup=markup,
    )


async def handle_pending_edit(
    message: Message, bot: Bot, file_cache: FileIdCache, btn_cycle
) -> bool:
    user_id = message.from_user.id
    if user_id not in EDIT_STATE:
        return False
    state = EDIT_STATE.pop(user_id)
    media_message = state["msg"]
    prompt_message = state["prompt"]
    media = _extract_media(media_message)
    if not media:
        return False
    media_type, file_id, src_ext = media
    fail_text = EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type])
    if src_ext is None and media_type in ("video", "document", "audio"):
        await prompt_message.edit_text(fail_text)
        return True
    parsed_range = _parse_edit_range(message.text)
    if not parsed_range:
        await prompt_message.edit_text(fail_text)
        return True
    start_value, end_value = parsed_range
    detail = f"{start_value}:{end_value}"
    action = f"edit_{media_type}"
    chat_id = message.chat.id
    edited = False
    cached = await file_cache.get_by_source(file_id, action, detail)
    if cached:
        try:
            markup = await next_markup(btn_cycle, chat_id)
            if media_type in _EDIT_MEDIA_BUILDERS:
                await _edit_prompt_media(prompt_message, media_type, cached, markup)
                edited = True
            else:
                await _reply_cached(message, media_type, cached, markup)
                await safe_delete(prompt_message)
            return True
        except Exception:
            await file_cache.delete_by_source(file_id, action, detail)
    temp_id = random.randint(100000, 999999)
    workdir = user_dir(user_id, temp_id)
    base = str(media_message.message_id)
    in_path = os.path.join(workdir, base)
    try:
        telegram_file = await bot.get_file(file_id)
        await bot.download_file(telegram_file.file_path, in_path)
        forced = _FORCED_EXT.get(media_type, src_ext)
        out_path = os.path.join(workdir, f"{base}{forced}")
        if media_type == "voice":
            trim_func = _trim_voice_reencode
        elif media_type in ("note", "animation"):
            trim_func = _trim_reencode
        else:
            trim_func = _trim
        success = await run_ffmpeg_op(
            message, trim_func, in_path, out_path, start_value, end_value
        )
        if success:
            markup = await next_markup(btn_cycle, chat_id)
            if media_type in _EDIT_MEDIA_BUILDERS:
                sent = await _edit_prompt_media(
                    prompt_message, media_type, FSInputFile(out_path), markup
                )
                edited = True
            else:
                sent = await _send_file(message, media_type, out_path, markup)
            await file_cache.set_by_source(
                file_id, action, detail, _file_id_of(sent, media_type)
            )
        else:
            await prompt_message.edit_text(fail_text)
            edited = True
    except Exception:
        await prompt_message.edit_text(fail_text)
        edited = True
    finally:
        if not edited:
            await safe_delete(prompt_message)
        cleanup(user_id, temp_id)
    return True
