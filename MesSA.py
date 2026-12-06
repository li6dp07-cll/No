import re
from asyncio import to_thread
from contextlib import suppress
from random import randint
from subprocess import CalledProcessError

from aiogram.exceptions import TelegramAPIError
from aiogram.types import FSInputFile, Message
from yt_dlp.utils import DownloadError

from bToN import FMT, get_formats
from cAsh import get_state, get_file_id, state_key, set_file_id
from FFMpe import convert_to_anim, convert_to_note, convert_to_voice
from Reply import (
    ANIM,
    DEFAULT,
    DL_FAIL,
    DL_START,
    MUTE,
    PROC_ERR,
    SEND_ERR,
    SEND_FAIL,
    VIDEO,
    VNOTE,
    VOICE,
)
from TrANs import BLOCKED_URL, adjust_case, cache_key, clean_name, user_directory
from yTdLp import fetch_media

SENDERS = {
    VOICE: Message.reply_voice,
    VNOTE: Message.reply_video_note,
    ANIM: Message.reply_animation,
    DEFAULT: Message.reply_document,
    VIDEO: Message.reply_video,
}
SENDER_ATTR = {
    VOICE: "voice",
    VNOTE: "video_note",
    ANIM: "animation",
    DEFAULT: "document",
    VIDEO: "video",
}
PROCESS = {VOICE: convert_to_voice, ANIM: convert_to_anim}


def is_blocked(text):
    return bool(re.match(BLOCKED_URL, text))


async def send_file(message, mode, path):
    msg = await SENDERS[mode](message, FSInputFile(path))
    return getattr(msg, SENDER_ATTR[mode]).file_id


async def send_cached(message, mode, file_id):
    await SENDERS[mode](message, file_id)


async def handle_download(message):
    user_id = message.from_user.id
    state = await get_state(state_key(message, user_id))
    mode = state["active"]
    on = get_formats(state, mode) if mode in FMT else set()
    ratio = state.get("ratio", "") if mode == ANIM else ""
    mute = MUTE in get_formats(state, VNOTE) if mode == VNOTE else False
    key = cache_key(message.text, mode, on, ratio, mute)

    cached = await get_file_id(key)
    if cached:
        try:
            return await send_cached(message, mode, cached)
        except TelegramAPIError:
            pass

    wait = await message.reply(DL_START)
    job_id = f"{message.message_id}{randint(100, 999)}"
    try:
        async with user_directory(user_id, job_id) as folder:
            try:
                path, uploader, title, video_id = await to_thread(
                    fetch_media, message.text, mode, folder
                )
                args = (on,) if mode in FMT else ()
                if mode == ANIM:
                    path = await convert_to_anim(message.chat.id, path, *args, ratio)
                elif mode == VNOTE:
                    path = await convert_to_note(message.chat.id, path, *args, mute)
                elif mode in PROCESS:
                    path = await PROCESS[mode](message.chat.id, path, *args)
                video = mode == DEFAULT and state["video"] == "1"
                if mode == DEFAULT and not video:
                    name = clean_name(uploader)
                    title_clean = clean_name(title, title=True)
                    if name and title_clean:
                        full = f"{name} - {title_clean}"
                    elif name:
                        full = name
                    elif title_clean:
                        full = title_clean
                    else:
                        full = video_id
                    filename = f"{adjust_case(full)}{path.suffix}"
                    msg = await message.reply_document(
                        FSInputFile(path, filename=filename)
                    )
                    file_id = msg.document.file_id
                else:
                    file_id = await send_file(message, VIDEO if video else mode, path)
                await set_file_id(key, file_id)
            except (DownloadError, KeyError):
                return await wait.edit_text(DL_FAIL)
            except (CalledProcessError, OSError):
                return await wait.edit_text(SEND_FAIL.format(PROC_ERR))
            except TelegramAPIError:
                return await wait.edit_text(SEND_FAIL.format(SEND_ERR))
            except Exception:
                return await wait.edit_text(DL_FAIL)
        await wait.delete()
    except Exception:
        with suppress(Exception):
            await wait.edit_text(DL_FAIL)
