from aiogram import Bot
from aiogram.types import (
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
    reply_message = await send_bot_msg(message, "edit_separator_msg")
    EDIT_STATE[message.from_user.id] = {
        "msg": message.reply_to_message,
        "prompt": reply_message,
    }
