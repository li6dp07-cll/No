import logging
import os
import random

from aiogram import Bot
from aiogram.types import FSInputFile, Message

from Reply import (
    BUTTON_NAMES,
    MEDIA_AUDIO,
    MEDIA_AUDIO_FILE,
    MERGE_APPLY,
    MERGE_FAIL,
    MERGE_KEYWORD,
    MERGE_NO_VIDEO,
    MERGE_PROMPT,
    MERGE_SAVED,
)
from bToN import build_specific_markup
from cAsh import get_mode_key, safe_delete
from cAsh_Two import FileIdCache, NoteSettings
from FFMpe import merge_audio_to_note
from MesSA import run_ffmpeg_op
from TrANs import cleanup, user_dir

log = logging.getLogger("voicebot")


async def _next_markup(btn_cycle, chat_id: int):
    index = await btn_cycle.get_index(chat_id)
    markup = build_specific_markup(index)
    await btn_cycle.advance(chat_id, len(BUTTON_NAMES))
    return markup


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
    if not reply:
        return False
    user_id = message.from_user.id
    if text == MERGE_KEYWORD:
        if not (reply.voice or reply.audio):
            return False
        audio_type = MEDIA_AUDIO if reply.voice else MEDIA_AUDIO_FILE
        file_id = reply.voice.file_id if reply.voice else reply.audio.file_id
        await merge.set(user_id, file_id, reply.message_id)
        await message.reply(MERGE_SAVED.format(audio_type))
        return True
    if text == MERGE_APPLY:
        if not reply.video_note:
            await merge.clear(user_id)
            await message.reply(MERGE_NO_VIDEO)
            return True
        stored = await merge.get(user_id)
        if not stored:
            return False
        audio_message_id, audio_file_id = stored
        await merge.clear(user_id)
        chat_id, _, mode_key = get_mode_key(message)
        settings = await note.get(mode_key)
        wait_message = await message.reply(MERGE_PROMPT.format(MEDIA_AUDIO))
        temp_id = random.randint(100000, 999999)
        workdir = user_dir(user_id, temp_id)
        video_path = os.path.join(workdir, str(reply.message_id))
        audio_path = os.path.join(workdir, str(audio_message_id))
        out_path = os.path.join(workdir, f"{reply.message_id}.mp4")
        edited = False
        try:
            video_file = await bot.get_file(reply.video_note.file_id)
            await bot.download_file(video_file.file_path, video_path)
            audio_file = await bot.get_file(audio_file_id)
            await bot.download_file(audio_file.file_path, audio_path)
            success = await run_ffmpeg_op(
                message,
                merge_audio_to_note,
                video_path,
                audio_path,
                out_path,
                reply.video_note.duration,
            )
            if success and os.path.exists(out_path):
                markup = await _next_markup(btn_cycle, chat_id)
                sent = await message.reply_video_note(
                    FSInputFile(out_path), reply_markup=markup
                )
                await file_cache.set_by_source(
                    reply.video_note.file_id,
                    "merge",
                    "direct",
                    sent.video_note.file_id,
                    settings,
                    "note",
                )
            else:
                await wait_message.edit_text(MERGE_FAIL.format(MEDIA_AUDIO))
                edited = True
        except Exception as exc:
            log.warning("merge failed: %s", exc)
            await wait_message.edit_text(MERGE_FAIL.format(MEDIA_AUDIO))
            edited = True
        finally:
            if not edited:
                await safe_delete(wait_message)
            cleanup(user_id, temp_id)
        return True
    return False
