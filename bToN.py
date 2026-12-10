import logging
import os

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
    BUTTON_NAMES,
    DEFAULT_SEND_DOCUMENT,
    DEFAULT_SEND_VIDEO,
    INTRUDER_ALLOW,
    INTRUDER_DENY,
    LANG_BACK,
    LANG_DISABLE,
    LANG_ENABLE,
    LANG_ENG,
    LANG_RUS,
    MODE_ANIMATION,
    MODE_DEFAULT,
    MODE_LANG,
    MODE_NOTE,
    MODE_VOICE,
    NOTE_CROP_ALT,
    NOTE_CROP_BOTTOM,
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

log = logging.getLogger("voicebot")
BUTTON_STYLES = ("primary", "success", "danger")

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


def parse_ids(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split("/") if part.strip().isdigit()]


def _unique_ids(ids: list[int]) -> list[int]:
    return list(dict.fromkeys(ids))


def _style(flag: bool) -> str:
    return "primary" if flag else "danger"


def _toggle_button(label_on, label_off, field, flag, owner_id, mode_key) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=label_on if flag else label_off,
        callback_data=f"toggle_state:{field}|{owner_id}|{mode_key}",
        style="primary" if flag else "danger",
    )


def build_buttons(ids: list[int]) -> list[tuple[int, str, str]]:
    return [
        (
            user_id,
            BUTTON_NAMES[index % len(BUTTON_NAMES)],
            BUTTON_STYLES[index % len(BUTTON_STYLES)],
        )
        for index, user_id in enumerate(_unique_ids(ids))
    ]


def build_markup(name: str, user_id: int, style: str) -> InlineKeyboardMarkup:
    button = InlineKeyboardButton(text=name, url=f"tg://user?id={user_id}", style=style)
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


def build_specific_markup(index: int) -> InlineKeyboardMarkup | None:
    ids = _unique_ids(parse_ids(os.environ.get("boT_NoTice", "")))
    if not ids:
        return None
    user_id = ids[index % len(ids)]
    name = BUTTON_NAMES[index % len(BUTTON_NAMES)]
    style = BUTTON_STYLES[index % len(BUTTON_STYLES)]
    return build_markup(name, user_id, style)


def build_intruder_markup(target_id: int, mode_key: str) -> InlineKeyboardMarkup:
    allow = InlineKeyboardButton(
        text=INTRUDER_ALLOW,
        callback_data=f"intruder:allow:{target_id}|{mode_key}",
        style="primary",
    )
    deny = InlineKeyboardButton(
        text=INTRUDER_DENY,
        callback_data=f"intruder:deny:{target_id}|{mode_key}",
        style="danger",
    )
    return InlineKeyboardMarkup(inline_keyboard=[[allow, deny]])


def build_mode_markup(current_mode, lang_active, owner_id, mode_key, is_private) -> InlineKeyboardMarkup:
    buttons = {
        "voice": InlineKeyboardButton(
            text=MODE_VOICE,
            callback_data=f"toggle:voice|{owner_id}|{mode_key}",
            style=_style(current_mode == "voice"),
        ),
        "default": InlineKeyboardButton(
            text=MODE_DEFAULT,
            callback_data=f"default_menu|{owner_id}|{mode_key}",
            style=_style(current_mode == "default"),
        ),
        "animation": InlineKeyboardButton(
            text=MODE_ANIMATION,
            callback_data=f"animation_menu|{owner_id}|{mode_key}",
            style=_style(current_mode == "animation"),
        ),
        "note": InlineKeyboardButton(
            text=MODE_NOTE,
            callback_data=f"note_menu|{owner_id}|{mode_key}",
            style=_style(current_mode == "note"),
        ),
    }
    rows = [
        [buttons["animation"]],
        [buttons["voice"], buttons["note"], buttons["default"]],
    ]
    if is_private:
        rows.append([
            InlineKeyboardButton(
                text=MODE_LANG,
                callback_data=f"lang|{owner_id}|{mode_key}",
                style=_style(lang_active),
            )
        ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_default_markup(settings, owner_id, mode_key, is_active) -> InlineKeyboardMarkup:
    send_as = settings.get("send_as", "document")
    return InlineKeyboardMarkup(inline_keyboard=[
        [_toggle_button(LANG_DISABLE, LANG_ENABLE, "default", is_active, owner_id, mode_key)],
        [
            InlineKeyboardButton(
                text=DEFAULT_SEND_DOCUMENT,
                callback_data=f"default_set:document|{owner_id}|{mode_key}",
                style=_style(send_as == "document"),
            ),
            InlineKeyboardButton(
                text=DEFAULT_SEND_VIDEO,
                callback_data=f"default_set:video|{owner_id}|{mode_key}",
                style=_style(send_as == "video"),
            ),
        ],
        [InlineKeyboardButton(text=LANG_BACK, callback_data=f"back:default|{owner_id}|{mode_key}", style="success")],
    ])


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
        rows.append([
            InlineKeyboardButton(
                text=NOTE_CROP_TOP,
                callback_data=f"note_crop:top|{owner_id}|{mode_key}",
                style=_style(crop_pos == "top"),
            ),
            InlineKeyboardButton(
                text=NOTE_CROP_ALT,
                callback_data=f"note_alt|{owner_id}|{mode_key}",
                style=_style(crop_alt),
            ),
            InlineKeyboardButton(
                text=NOTE_CROP_BOTTOM,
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


def build_lang_markup(lang_active, current_code, owner_id, mode_key) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_toggle_button(LANG_DISABLE, LANG_ENABLE, "lang", lang_active, owner_id, mode_key)],
        [
            InlineKeyboardButton(
                text=LANG_ENG,
                callback_data=f"setlang:en|{owner_id}|{mode_key}",
                style=_style(current_code == "en"),
            ),
            InlineKeyboardButton(
                text=LANG_RUS,
                callback_data=f"setlang:ru|{owner_id}|{mode_key}",
                style=_style(current_code == "ru"),
            ),
        ],
        [InlineKeyboardButton(text=LANG_BACK, callback_data=f"back:lang|{owner_id}|{mode_key}", style="success")],
    ])
