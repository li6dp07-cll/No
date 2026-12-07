from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from Reply import (
    ACTIVATE_BUTTON,
    ANIMATION_BUTTON,
    BACK_BUTTON,
    DEACTIVATE_BUTTON,
    DEFAULT_BUTTON,
    ENG_BUTTON,
    LANG_BUTTON,
    RUS_BUTTON,
    VIDEO_NOTE_BUTTON,
    VOICE_BUTTON,
)
from cAsh import ANIMATION, DEFAULT, TRANS_EN, TRANS_RU, VIDEO_NOTE, VOICE


STYLE_ACTIVE = "primary"
STYLE_INACTIVE = "danger"
STYLE_BACK = "success"
STYLE_LANG_ACTIVE = "success"

ACTIVATE = "activate"
DEACTIVATE = "deactivate"
BACK = "back"
ANIMATION_ACTIVATE = "animation_activate"
ANIMATION_DEACTIVATE = "animation_deactivate"
DEFAULT_ACTIVATE = "default_activate"
DEFAULT_DEACTIVATE = "default_deactivate"
LANG = "lang"
LANG_ACTIVATE = "lang_activate"
LANG_DEACTIVATE = "lang_deactivate"
RUS = "rus"
ENG = "eng"


def _build_submenu(
    text: str, callback_data: str, style: str
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=text,
        callback_data=callback_data,
        style=style,
    )
    builder.button(
        text=BACK_BUTTON,
        callback_data=BACK,
        style=STYLE_BACK,
    )
    builder.adjust(1)
    return builder.as_markup()


def build_mode_keyboard(
    voice_active: bool,
    video_note_active: bool,
    animation_active: bool,
    default_active: bool,
    lang_active: bool,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=VOICE_BUTTON,
        callback_data=VOICE,
        style=STYLE_ACTIVE if voice_active else STYLE_INACTIVE,
    )
    builder.button(
        text=VIDEO_NOTE_BUTTON,
        callback_data=VIDEO_NOTE,
        style=STYLE_ACTIVE if video_note_active else STYLE_INACTIVE,
    )
    builder.button(
        text=ANIMATION_BUTTON,
        callback_data=ANIMATION,
        style=STYLE_ACTIVE if animation_active else STYLE_INACTIVE,
    )
    builder.button(
        text=DEFAULT_BUTTON,
        callback_data=DEFAULT,
        style=STYLE_ACTIVE if default_active else STYLE_INACTIVE,
    )
    builder.button(
        text=LANG_BUTTON,
        callback_data=LANG,
        style=STYLE_LANG_ACTIVE if lang_active else STYLE_INACTIVE,
    )
    builder.adjust(1)
    return builder.as_markup()


def build_video_note_submenu(enabled: bool) -> InlineKeyboardMarkup:
    return _build_submenu(
        text=DEACTIVATE_BUTTON if enabled else ACTIVATE_BUTTON,
        callback_data=DEACTIVATE if enabled else ACTIVATE,
        style=STYLE_ACTIVE if enabled else STYLE_INACTIVE,
    )


def build_animation_submenu(enabled: bool) -> InlineKeyboardMarkup:
    return _build_submenu(
        text=DEACTIVATE_BUTTON if enabled else ACTIVATE_BUTTON,
        callback_data=(
            ANIMATION_DEACTIVATE if enabled else ANIMATION_ACTIVATE
        ),
        style=STYLE_ACTIVE if enabled else STYLE_INACTIVE,
    )


def build_default_submenu(enabled: bool) -> InlineKeyboardMarkup:
    return _build_submenu(
        text=DEACTIVATE_BUTTON if enabled else ACTIVATE_BUTTON,
        callback_data=(
            DEFAULT_DEACTIVATE if enabled else DEFAULT_ACTIVATE
        ),
        style=STYLE_ACTIVE if enabled else STYLE_INACTIVE,
    )


def build_lang_submenu(enabled: bool, lang: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=DEACTIVATE_BUTTON if enabled else ACTIVATE_BUTTON,
        callback_data=(
            LANG_DEACTIVATE if enabled else LANG_ACTIVATE
        ),
        style=STYLE_ACTIVE if enabled else STYLE_INACTIVE,
    )
    builder.button(
        text=RUS_BUTTON,
        callback_data=RUS,
        style=STYLE_ACTIVE if lang == TRANS_RU else STYLE_INACTIVE,
    )
    builder.button(
        text=ENG_BUTTON,
        callback_data=ENG,
        style=STYLE_ACTIVE if lang == TRANS_EN else STYLE_INACTIVE,
    )
    builder.button(
        text=BACK_BUTTON,
        callback_data=BACK,
        style=STYLE_BACK,
    )
    builder.adjust(1)
    return builder.as_markup()
