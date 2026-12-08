import logging
import os

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from Reply import (
    BUTTON_NAMES,
    DEFAULT_SEND_DOCUMENT,
    DEFAULT_SEND_VIDEO,
    LANG_BACK,
    LANG_DISABLE,
    LANG_ENABLE,
    LANG_ENG,
    LANG_RUS,
    MODE_DEFAULT,
    MODE_LANG,
    MODE_NOTE,
    MODE_STICKER,
    MODE_VOICE,
    STICKER_DIMENSIONS,
    STICKER_DIM_9_16,
    STICKER_DIM_16_9,
    STICKER_DISABLE,
    STICKER_DOUBLE_ROTATE,
    STICKER_ENABLE,
    STICKER_FLIP,
    STICKER_LANDSCAPE,
    STICKER_PORTRAIT,
)

log = logging.getLogger("voicebot")
BUTTON_STYLES = ("primary", "success", "danger")


def parse_ids(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split("/") if part.strip().isdigit()]


def _unique_ids(ids: list[int]) -> list[int]:
    return list(dict.fromkeys(ids))


def _style(flag: bool) -> str:
    return "primary" if flag else "danger"


def _toggle_button(label_on: str, label_off: str, field: str, flag: bool, owner_id: int, mode_key: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=label_on if flag else label_off,
        callback_data=f"toggle_state:{field}|{owner_id}|{mode_key}",
        style="primary" if flag else "danger",
    )


def build_buttons(ids: list[int]) -> list[tuple[int, str, str]]:
    result = []
    for index, user_id in enumerate(_unique_ids(ids)):
        result.append((
            user_id,
            BUTTON_NAMES[index % len(BUTTON_NAMES)],
            BUTTON_STYLES[index % len(BUTTON_STYLES)],
        ))
    return result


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


def build_mode_markup(current_mode: str, lang_active: bool, owner_id: int, mode_key: str, is_private: bool) -> InlineKeyboardMarkup:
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
        "sticker": InlineKeyboardButton(
            text=MODE_STICKER,
            callback_data=f"sticker_menu|{owner_id}|{mode_key}",
            style=_style(current_mode == "sticker"),
        ),
        "note": InlineKeyboardButton(
            text=MODE_NOTE,
            callback_data=f"toggle:note|{owner_id}|{mode_key}",
            style=_style(current_mode == "note"),
        ),
    }
    rows = [
        [buttons["sticker"]],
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


def build_default_markup(settings: dict, owner_id: int, mode_key: str, is_active: bool) -> InlineKeyboardMarkup:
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


def build_sticker_markup(settings: dict, owner_id: int, mode_key: str, is_active: bool) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=STICKER_DIMENSIONS,
            callback_data=f"dimensions_menu|{owner_id}|{mode_key}",
            style="success" if settings.get("crop_ratio", "none") == "none" else "primary",
        )],
        [
            InlineKeyboardButton(
                text=STICKER_PORTRAIT,
                callback_data=f"sticker_set:portrait|{owner_id}|{mode_key}",
                style=_style(settings["portrait"]),
            ),
            _toggle_button(STICKER_DISABLE, STICKER_ENABLE, "sticker", is_active, owner_id, mode_key),
            InlineKeyboardButton(
                text=STICKER_LANDSCAPE,
                callback_data=f"sticker_set:landscape|{owner_id}|{mode_key}",
                style=_style(settings["landscape"]),
            ),
        ],
        [
            InlineKeyboardButton(
                text=STICKER_DOUBLE_ROTATE,
                callback_data=f"sticker_set:double_rotate|{owner_id}|{mode_key}",
                style=_style(settings.get("double_rotate", False)),
            ),
            InlineKeyboardButton(
                text=STICKER_FLIP,
                callback_data=f"sticker_set:flip|{owner_id}|{mode_key}",
                style=_style(settings["flip_left"]),
            ),
        ],
        [InlineKeyboardButton(text=LANG_BACK, callback_data=f"back:sticker|{owner_id}|{mode_key}", style="success")],
    ])


def build_dimensions_markup(settings: dict, owner_id: int, mode_key: str) -> InlineKeyboardMarkup:
    crop_ratio = settings.get("crop_ratio", "none")
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=STICKER_DIM_9_16,
                callback_data=f"dim_ratio:9_16|{owner_id}|{mode_key}",
                style=_style(crop_ratio == "9:16"),
            ),
            InlineKeyboardButton(
                text=STICKER_DIM_16_9,
                callback_data=f"dim_ratio:16_9|{owner_id}|{mode_key}",
                style=_style(crop_ratio == "16:9"),
            ),
        ],
        [InlineKeyboardButton(text=LANG_BACK, callback_data=f"sticker_menu|{owner_id}|{mode_key}", style="success")],
    ])


def build_lang_markup(lang_active: bool, current_code: str, owner_id: int, mode_key: str) -> InlineKeyboardMarkup:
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
