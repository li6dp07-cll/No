import logging

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from Reply import (
    ANIMATION_CROP_BOTTOM,
    ANIMATION_CROP_TOP,
    ANIMATION_DIMENSIONS,
    ANIMATION_DIM_9_16,
    ANIMATION_DIM_16_9,
    ANIMATION_DISABLE,
    ANIMATION_DOUBLE_ROTATE,
    ANIMATION_ENABLE,
    ANIMATION_FLIP,
    ANIMATION_LANDSCAPE,
    ANIMATION_PORTRAIT,
    LANG_BACK,
    NOTE_CROP_ALT,
    NOTE_CROP_BOTTOM,
    NOTE_CROP_LEFT,
    NOTE_CROP_RIGHT,
    NOTE_CROP_TOP,
    NOTE_DIMENSIONS,
    NOTE_DIM_9_16,
    NOTE_DIM_16_9,
    NOTE_DISABLE,
    NOTE_DOUBLE_ROTATE,
    NOTE_ENABLE,
    NOTE_FLIP,
    NOTE_LANDSCAPE,
    NOTE_PORTRAIT,
)
from bToN import _style, _toggle_button

log = logging.getLogger("voicebot")

_FEATURE_LABELS = {
    "animation": (
        ANIMATION_ENABLE, ANIMATION_DISABLE,
        ANIMATION_LANDSCAPE, ANIMATION_PORTRAIT,
        ANIMATION_DOUBLE_ROTATE, ANIMATION_FLIP,
        ANIMATION_DIMENSIONS, ANIMATION_DIM_9_16, ANIMATION_DIM_16_9,
    ),
    "note": (
        NOTE_ENABLE, NOTE_DISABLE,
        NOTE_LANDSCAPE, NOTE_PORTRAIT,
        NOTE_DOUBLE_ROTATE, NOTE_FLIP,
        NOTE_DIMENSIONS, NOTE_DIM_9_16, NOTE_DIM_16_9,
    ),
}


def _feature_markup(settings, owner_id, mode_key, is_active, prefix) -> InlineKeyboardMarkup:
    enable_label, disable_label, landscape_label, portrait_label, double_rotate_label, flip_label, dimensions_label, _, _ = _FEATURE_LABELS[prefix]
    rows = [
        [InlineKeyboardButton(
            text=dimensions_label,
            callback_data=f"{prefix}_dimensions_menu|{owner_id}|{mode_key}",
            style="success" if settings.get("crop_ratio", "none") == "none" else "primary",
        )],
        [
            InlineKeyboardButton(
                text=portrait_label,
                callback_data=f"{prefix}_set:portrait|{owner_id}|{mode_key}",
                style=_style(settings["portrait"]),
            ),
            _toggle_button(disable_label, enable_label, prefix, is_active, owner_id, mode_key),
            InlineKeyboardButton(
                text=landscape_label,
                callback_data=f"{prefix}_set:landscape|{owner_id}|{mode_key}",
                style=_style(settings["landscape"]),
            ),
        ],
        [
            InlineKeyboardButton(
                text=double_rotate_label,
                callback_data=f"{prefix}_set:double_rotate|{owner_id}|{mode_key}",
                style=_style(settings.get("double_rotate", False)),
            ),
            InlineKeyboardButton(
                text=flip_label,
                callback_data=f"{prefix}_set:flip|{owner_id}|{mode_key}",
                style=_style(settings["flip_left"]),
            ),
        ],
    ]
    if prefix == "note":
        crop_pos = settings.get("crop_pos", "center")
        crop_alt = settings.get("crop_alt", False)
        top_label = NOTE_CROP_RIGHT if crop_alt else NOTE_CROP_TOP
        bottom_label = NOTE_CROP_LEFT if crop_alt else NOTE_CROP_BOTTOM
        rows.append([
            InlineKeyboardButton(
                text=top_label,
                callback_data=f"note_crop:top|{owner_id}|{mode_key}",
                style=_style(crop_pos == "top"),
            ),
            InlineKeyboardButton(
                text=NOTE_CROP_ALT,
                callback_data=f"note_alt|{owner_id}|{mode_key}",
                style=_style(crop_alt),
            ),
            InlineKeyboardButton(
                text=bottom_label,
                callback_data=f"note_crop:bottom|{owner_id}|{mode_key}",
                style=_style(crop_pos == "bottom"),
            ),
        ])
    rows.append([InlineKeyboardButton(text=LANG_BACK, callback_data=f"back:{prefix}|{owner_id}|{mode_key}", style="success")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _feature_dimensions_markup(settings, owner_id, mode_key, prefix) -> InlineKeyboardMarkup:
    *_, dim_9_16, dim_16_9 = _FEATURE_LABELS[prefix]
    crop_ratio = settings.get("crop_ratio", "none")
    rows = [
        [
            InlineKeyboardButton(
                text=dim_9_16,
                callback_data=f"{prefix}_dim_ratio:9_16|{owner_id}|{mode_key}",
                style=_style(crop_ratio == "9:16"),
            ),
            InlineKeyboardButton(
                text=dim_16_9,
                callback_data=f"{prefix}_dim_ratio:16_9|{owner_id}|{mode_key}",
                style=_style(crop_ratio == "16:9"),
            ),
        ],
    ]
    if prefix == "animation":
        crop_pos = settings.get("crop_pos", "center")
        rows.append([
            InlineKeyboardButton(
                text=ANIMATION_CROP_TOP,
                callback_data=f"animation_crop:top|{owner_id}|{mode_key}",
                style=_style(crop_pos == "top"),
            ),
            InlineKeyboardButton(
                text=ANIMATION_CROP_BOTTOM,
                callback_data=f"animation_crop:bottom|{owner_id}|{mode_key}",
                style=_style(crop_pos == "bottom"),
            ),
        ])
    rows.append([InlineKeyboardButton(text=LANG_BACK, callback_data=f"{prefix}_menu|{owner_id}|{mode_key}", style="success")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_animation_markup(settings, owner_id, mode_key, is_active) -> InlineKeyboardMarkup:
    return _feature_markup(settings, owner_id, mode_key, is_active, "animation")


def build_animation_dimensions_markup(settings, owner_id, mode_key) -> InlineKeyboardMarkup:
    return _feature_dimensions_markup(settings, owner_id, mode_key, "animation")


def build_note_markup(settings, owner_id, mode_key, is_active) -> InlineKeyboardMarkup:
    return _feature_markup(settings, owner_id, mode_key, is_active, "note")


def build_note_dimensions_markup(settings, owner_id, mode_key) -> InlineKeyboardMarkup:
    return _feature_dimensions_markup(settings, owner_id, mode_key, "note")