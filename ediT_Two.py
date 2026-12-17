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
    BUTTON_NAMES,
    EDIT_FAIL_MSG,
    MEDIA_ANIMATION,
    MEDIA_AUDIO,
    MEDIA_AUDIO_FILE,
    MEDIA_DOC,
    MEDIA_NOTE,
    MEDIA_VIDEO,
)
from bToN import build_specific_markup
from cAsh import safe_delete
from cAsh_Two import FileIdCache
from FFMpe import _trim, _trim_reencode, _trim_voice_reencode
from MesSA import run_ffmpeg_op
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

_EDIT_MEDIA_TYPES = ("animation", "video", "audio", "document")


async def _next_markup(btn_cycle, chat_id: int):
    index = await btn_cycle.get_index(chat_id)
    markup = build_specific_markup(index)
    await btn_cycle.advance(chat_id, len(BUTTON_NAMES))
    return markup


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
    if src_ext is None and media_type in ("video", "document", "audio"):
        await prompt_message.edit_text(
            EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type])
        )
        return True
    text_value = message.text.strip()
    clean_text = re.sub(r"[/\-]", " ", text_value)
    segments = [segment for segment in clean_text.split() if segment]
    if len(segments) == 1:
        start_value, end_value = "0", segments[0].strip()
        if _parse_time(end_value) is None:
            await prompt_message.edit_text(
                EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type])
            )
            return True
    elif len(segments) == 2:
        start_value, end_value = segments[0].strip(), segments[1].strip()
        if _parse_time(start_value) is None or _parse_time(end_value) is None:
            await prompt_message.edit_text(
                EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type])
            )
            return True
    else:
        await prompt_message.edit_text(
            EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type])
        )
        return True
    detail = f"{start_value}:{end_value}"
    action = f"edit_{media_type}"
    chat_id = message.chat.id
    edited = False
    cached = await file_cache.get_by_source(file_id, action, detail)
    if cached:
        try:
            if media_type in _EDIT_MEDIA_TYPES:
                markup = await _next_markup(btn_cycle, chat_id)
                if media_type == "animation":
                    sent = await prompt_message.edit_media(
                        InputMediaAnimation(media=cached),
                        reply_markup=markup,
                    )
                elif media_type == "video":
                    sent = await prompt_message.edit_media(
                        InputMediaVideo(media=cached),
                        reply_markup=markup,
                    )
                elif media_type == "audio":
                    sent = await prompt_message.edit_media(
                        InputMediaAudio(media=cached),
                        reply_markup=markup,
                    )
                else:
                    sent = await prompt_message.edit_media(
                        InputMediaDocument(media=cached),
                        reply_markup=markup,
                    )
                edited = True
            else:
                markup = await _next_markup(btn_cycle, chat_id)
                await _reply_cached(message, media_type, cached, markup)
                await safe_delete(prompt_message)
            return True
        except Exception:
            await file_cache.delete_by_source(file_id, action, detail)
    is_private = message.chat.type == "private"
    temp_id = random.randint(100000, 999999)
    workdir = user_dir(chat_id, user_id, bot.id, is_private, temp_id)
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
            if media_type in _EDIT_MEDIA_TYPES:
                markup = await _next_markup(btn_cycle, chat_id)
                if media_type == "animation":
                    sent = await prompt_message.edit_media(
                        InputMediaAnimation(media=FSInputFile(out_path)),
                        reply_markup=markup,
                    )
                elif media_type == "video":
                    sent = await prompt_message.edit_media(
                        InputMediaVideo(media=FSInputFile(out_path)),
                        reply_markup=markup,
                    )
                elif media_type == "audio":
                    sent = await prompt_message.edit_media(
                        InputMediaAudio(media=FSInputFile(out_path)),
                        reply_markup=markup,
                    )
                else:
                    sent = await prompt_message.edit_media(
                        InputMediaDocument(media=FSInputFile(out_path)),
                        reply_markup=markup,
                    )
                edited = True
            else:
                markup = await _next_markup(btn_cycle, chat_id)
                sent = await _send_file(message, media_type, out_path, markup)
            await file_cache.set_by_source(
                file_id, action, detail, _file_id_of(sent, media_type)
            )
        else:
            await prompt_message.edit_text(
                EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type])
            )
            edited = True
    except Exception:
        await prompt_message.edit_text(
            EDIT_FAIL_MSG.format(_MEDIA_NAMES[media_type])
        )
        edited = True
    finally:
        if not edited:
            await safe_delete(prompt_message)
        cleanup(chat_id, user_id, bot.id, is_private, temp_id)
    return True