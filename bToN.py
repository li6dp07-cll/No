import logging
import os

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from Reply import (
    BUTTON_NAMES,
    CLEAN_TOGGLE,
    DEFAULT_SEND_DOCUMENT,
    DEFAULT_SEND_VIDEO,
    DISABLE,
    ENABLE,
    INTRUDER_ALLOW,
    INTRUDER_DENY,
    LANG_BACK,
    LANG_ENG,
    LANG_RUS,
    MODE_ANIMATION,
    MODE_DEFAULT,
    MODE_LANG,
    MODE_NOTE,
    MODE_VOICE,
    RESTRICT_TOGGLE,
)

log = logging.getLogger("voicebot")
BUTTON_STYLES = ("primary", "success", "danger")


def parse_ids(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split("/") if part.strip().isdigit()]


def _unique_ids(ids: list[int]) -> list[int]:
    return list(dict.fromkeys(ids))


def _env_ids() -> list[int]:
    return _unique_ids(parse_ids(os.environ.get("boT_NoTice", "")))


def _style(flag: bool) -> str:
    return "primary" if flag else "danger"


def _toggle_button(
    label_on, label_off, field, flag, owner_id, mode_key
) -> InlineKeyboardButton:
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
    button = InlineKeyboardButton(
        text=name, url=f"tg://user?id={user_id}", style=style
    )
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


def build_specific_markup(index: int) -> InlineKeyboardMarkup | None:
    ids = _env_ids()
    if not ids:
        return None
    user_id = ids[index % len(ids)]
    name = BUTTON_NAMES[index % len(BUTTON_NAMES)]
    style = BUTTON_STYLES[index % len(BUTTON_STYLES)]
    return build_markup(name, user_id, style)


def build_intruder_markup(target_id: int) -> InlineKeyboardMarkup:
    allow = InlineKeyboardButton(
        text=INTRUDER_ALLOW,
        callback_data=f"intruder:allow:{target_id}",
        style="primary",
    )
    deny = InlineKeyboardButton(
        text=INTRUDER_DENY,
        callback_data=f"intruder:deny:{target_id}",
        style="danger",
    )
    return InlineKeyboardMarkup(inline_keyboard=[[allow, deny]])


def build_mode_markup(
    current_mode,
    lang_active,
    owner_id,
    mode_key,
    is_private,
    restrict_active=False,
    clean_active=False,
) -> InlineKeyboardMarkup:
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
        rows.append(
            [
                InlineKeyboardButton(
                    text=MODE_LANG,
                    callback_data=f"lang|{owner_id}|{mode_key}",
                    style=_style(lang_active),
                ),
                InlineKeyboardButton(
                    text=CLEAN_TOGGLE,
                    callback_data=f"clean_toggle|{owner_id}|{mode_key}",
                    style=_style(clean_active),
                ),
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text=CLEAN_TOGGLE,
                    callback_data=f"clean_toggle|{owner_id}|{mode_key}",
                    style=_style(clean_active),
                ),
                InlineKeyboardButton(
                    text=RESTRICT_TOGGLE,
                    callback_data=f"restrict_toggle|{owner_id}|{mode_key}",
                    style=_style(restrict_active),
                ),
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_default_markup(
    settings, owner_id, mode_key, is_active
) -> InlineKeyboardMarkup:
    send_as = settings.get("send_as", "document")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_toggle_button(DISABLE, ENABLE, "default", is_active, owner_id, mode_key)],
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
            [
                InlineKeyboardButton(
                    text=LANG_BACK,
                    callback_data=f"back:default|{owner_id}|{mode_key}",
                    style="success",
                )
            ],
        ]
    )


def build_lang_markup(
    lang_active, current_code, owner_id, mode_key
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_toggle_button(DISABLE, ENABLE, "lang", lang_active, owner_id, mode_key)],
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
            [
                InlineKeyboardButton(
                    text=LANG_BACK,
                    callback_data=f"back:lang|{owner_id}|{mode_key}",
                    style="success",
                )
            ],
        ]
    )
