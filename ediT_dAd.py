from aiogram import Bot
from aiogram.types import (
    FSInputFile,
    InputMediaAnimation,
    InputMediaAudio,
    InputMediaDocument,
    InputMediaVideo,
    Message,
)

from MesSA_dAd import send_bot_msg
from Reply import (
    MEDIA_ANIMATION,
    MEDIA_AUDIO,
    MEDIA_AUDIO_FILE,
    MEDIA_DOC,
    MEDIA_NOTE,
    MEDIA_VIDEO,
)
from bToN import send_with_safe_markup
from cAsH_dAd import EDIT_STATE
from ediT_cV import _extract_media

_MEDIA_NAMES = {
    "voice": MEDIA_AUDIO,
    "note": MEDIA_NOTE,
    "animation": MEDIA_ANIMATION,
    "video": MEDIA_VIDEO,
    "document": MEDIA_DOC,
    "audio": MEDIA_AUDIO_FILE,
}

_REPLIERS = {
    "voice": lambda message, file_id, markup=None: send_with_safe_markup(
        message.reply_voice, file_id, reply_markup=markup
    ),
    "note": lambda message, file_id, markup=None: send_with_safe_markup(
        message.reply_video_note, file_id, reply_markup=markup
    ),
    "animation": lambda message, file_id, markup=None: send_with_safe_markup(
        message.reply_animation, file_id, reply_markup=markup
    ),
    "document": lambda message, file_id, markup=None: send_with_safe_markup(
        message.reply_document, file_id, reply_markup=markup
    ),
    "video": lambda message, file_id, markup=None: send_with_safe_markup(
        message.reply_video, file_id, reply_markup=markup
    ),
    "audio": lambda message, file_id, markup=None: send_with_safe_markup(
        message.reply_audio, file_id, reply_markup=markup
    ),
}

_FILE_ID_KEYS = {
    "voice": "voice",
    "note": "video_note",
    "animation": "animation",
    "document": "document",
    "video": "video",
    "audio": "audio",
}

_FORCED_EXT = {"voice": ".ogg", "note": ".mp4", "animation": ".mp4"}

_EDIT_MEDIA_BUILDERS = {
    "animation": InputMediaAnimation,
    "video": InputMediaVideo,
    "audio": InputMediaAudio,
    "document": InputMediaDocument,
}


async def set_edit_state(message: Message, bot: Bot) -> None:
    media = _extract_media(message.reply_to_message)
    if not media:
        return
    media_type, file_id, src_ext = media
    audio = message.reply_to_message.audio
    reply_message = await send_bot_msg(message, "edit_separator_msg")
    await EDIT_STATE.set(
        message.from_user.id,
        {
            "chat_id": reply_message.chat.id,
            "prompt_id": reply_message.message_id,
            "media_msg_id": message.reply_to_message.message_id,
            "media_type": media_type,
            "file_id": file_id,
            "src_ext": src_ext,
            "file_name": audio.file_name if audio else None,
            "title": audio.title if audio else None,
            "performer": audio.performer if audio else None,
            "thumb_id": audio.thumbnail.file_id if (audio and audio.thumbnail) else None,
            "attempts": 0,
        },
    )


def _reply_cached(message: Message, media_type: str, file_id: str, markup=None):
    return _REPLIERS[media_type](message, file_id, markup)


def _send_file(message: Message, media_type: str, path: str, markup=None):
    return _reply_cached(message, media_type, FSInputFile(path), markup)


def _file_id_of(sent, media_type: str) -> str:
    return getattr(sent, _FILE_ID_KEYS[media_type]).file_id
