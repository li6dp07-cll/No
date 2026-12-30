import logging
import os
import random

from aiogram import Bot
from aiogram.types import FSInputFile, Message

from FFMpe import merge_audio_to_note
from MesSA_Two import download_tg_file, run_ffmpeg_op
from MesSA_dAd import send_bot_msg
from Reply import (
    MEDIA_AUDIO,
    MEDIA_AUDIO_FILE,
    MERGE_APPLY,
    MERGE_KEYWORD,
    NOTE_REPLY_APPLY,
    NOTE_REPLY_KEYWORD,
)
from TrANs import cleanup, user_dir
from bToN import send_with_safe_markup
from bToN_Two import build_merge_shortest_markup
from cAsH import FileIdCache
from cAsH_Two import get_mode_key
from cAsH_cV import NoteSettings

log = logging.getLogger("voicebot")


async def handle_merge_keyword(
    message: Message,
    bot: Bot,
    text: str,
    merge,
    note: NoteSettings,
    file_cache: FileIdCache,
    btn_cycle,
) -> bool:
    reply = message.reply_to_message
    user_id = message.from_user.id
    if text == MERGE_KEYWORD:
        if not reply or not (reply.voice or reply.audio):
            return False
        if reply.voice:
            audio_type = MEDIA_AUDIO
            file_id = reply.voice.file_id
            audio_kind = "voice"
        else:
            audio_type = MEDIA_AUDIO_FILE
            file_id = reply.audio.file_id
            audio_kind = "audio"
        await merge.set(user_id, file_id, reply.message_id, audio_kind, False)
        await send_bot_msg(
            message,
            "merge_saved",
            args=(audio_type,),
            reply_markup=build_merge_shortest_markup(user_id, False),
        )
        return True
    if text == MERGE_APPLY:
        if not reply or not reply.video_note:
            await merge.clear(user_id)
            await send_bot_msg(message, "merge_no_video")
            return True
        stored = await merge.get(user_id)
        if not stored:
            return False
        audio_message_id, audio_file_id, audio_kind, shortest = stored
        audio_type = MEDIA_AUDIO if audio_kind == "voice" else MEDIA_AUDIO_FILE
        await merge.clear(user_id)
        chat_id, _, mode_key = get_mode_key(message)
        settings = await note.get(mode_key)
        temp_id = random.randint(100000, 999999)
        workdir = user_dir(user_id, temp_id)
        video_path = os.path.join(workdir, str(reply.message_id))
        audio_path = os.path.join(workdir, str(audio_message_id))
        out_path = os.path.join(workdir, f"{reply.message_id}.mp4")
        try:
            await download_tg_file(bot, reply.video_note.file_id, video_path)
            await download_tg_file(bot, audio_file_id, audio_path)
            success = await run_ffmpeg_op(
                message,
                merge_audio_to_note,
                video_path,
                audio_path,
                out_path,
                reply.video_note.duration,
                shortest,
            )
            if success and os.path.exists(out_path):
                markup = None
                sent = await send_with_safe_markup(
                    message.reply_video_note,
                    FSInputFile(out_path),
                    reply_markup=markup,
                )
                await file_cache.set_by_source(
                    reply.video_note.file_id,
                    "merge",
                    "shortest" if shortest else "direct",
                    sent.video_note.file_id,
                    settings,
                    "note",
                )
            else:
                await send_bot_msg(message, "merge_fail", args=(audio_type,))
        except Exception as exc:
            log.warning("merge failed: %s", exc)
            await send_bot_msg(message, "merge_fail", args=(audio_type,))
        finally:
            cleanup(user_id, temp_id)
        return True
    return False


async def handle_note_reply_keyword(
    message: Message,
    text: str,
    note_reply,
) -> bool:
    reply = message.reply_to_message
    user_id = message.from_user.id
    if text == NOTE_REPLY_KEYWORD:
        if not reply or not reply.video_note:
            return False
        await note_reply.set(user_id, reply.video_note.file_id)
        await send_bot_msg(message, "note_reply_wait_msg")
        return True
    if text == NOTE_REPLY_APPLY:
        if not reply:
            return False
        file_id = await note_reply.get(user_id)
        if not file_id:
            return False
        await note_reply.clear(user_id)
        await reply.reply_video_note(file_id)
        return True
    return False
