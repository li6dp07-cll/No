from aiogram.types import FSInputFile, InputMediaAudio, Message

from bToN import send_with_safe_markup
from cAsH_Two import safe_delete
from ediT_dAd import _EDIT_MEDIA_BUILDERS, _FILE_ID_KEYS, _REPLIERS


def _reply_cached(message: Message, media_type: str, file_id: str, markup=None):
    return _REPLIERS[media_type](message, file_id, markup)


def _send_file(message: Message, media_type: str, path: str, markup=None):
    return _reply_cached(message, media_type, FSInputFile(path), markup)


def _file_id_of(sent, media_type: str) -> str:
    return getattr(sent, _FILE_ID_KEYS[media_type]).file_id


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
