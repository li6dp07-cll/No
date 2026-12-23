import os

from aiogram.types import FSInputFile, InputMediaAudio, Message

from FFMpe import _trim, _trim_reencode, _trim_voice_reencode
from MesSA_Two import download_tg_file, run_ffmpeg_op
from MesSA_Two import edit_bot_msg
from bToN import next_markup, send_with_safe_markup
from cAsH_Two import safe_delete
from ediT_dAd import _EDIT_MEDIA_BUILDERS, _FORCED_EXT, _file_id_of, _reply_cached, _send_file


async def _edit_prompt_media(
    prompt_message,
    media_type: str,
    media,
    markup,
    media_message: Message | None = None,
    thumb_path: str | None = None,
):
    if not getattr(prompt_message, "text", None):
        await safe_delete(prompt_message)
        return await _reply_cached(prompt_message, media_type, media, markup)
    if media_type == "audio" and media_message and media_message.audio:
        audio = media_message.audio
        input_media = InputMediaAudio(
            media=media,
            title=audio.title,
            performer=audio.performer,
            thumbnail=FSInputFile(thumb_path) if thumb_path else None,
        )
    else:
        input_media = _EDIT_MEDIA_BUILDERS[media_type](media=media)
    return await send_with_safe_markup(
        prompt_message.edit_media, input_media, reply_markup=markup
    )


async def _run_edit_and_send(
    message,
    bot,
    media_message,
    prompt_message,
    media_type,
    file_id,
    src_ext,
    start_value,
    end_value,
    action,
    detail,
    fail_args,
    workdir,
    base,
    file_cache,
    btn_cycle,
) -> bool:
    in_path = os.path.join(workdir, base)
    await download_tg_file(bot, file_id, in_path)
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
    if not success:
        await edit_bot_msg(prompt_message, "edit_fail_msg", args=fail_args)
        return True
    markup = await next_markup(btn_cycle, message.chat.id)
    edited = False
    if media_type in _EDIT_MEDIA_BUILDERS:
        filename = None
        thumb_path = None
        if media_type == "audio" and media_message.audio:
            filename = media_message.audio.file_name
            if media_message.audio.thumbnail:
                thumb_path = os.path.join(workdir, f"{base}_thumb.jpg")
                await download_tg_file(
                    bot, media_message.audio.thumbnail.file_id, thumb_path
                )
        sent = await _edit_prompt_media(
            prompt_message,
            media_type,
            FSInputFile(out_path, filename=filename),
            markup,
            media_message,
            thumb_path,
        )
        edited = True
    else:
        sent = await _send_file(message, media_type, out_path, markup)
    await file_cache.set_by_source(
        file_id, action, detail, _file_id_of(sent, media_type)
    )
    return edited
