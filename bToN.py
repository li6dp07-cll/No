import logging
import os

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from Reply import BUTTON_NAMES
from bToN_cV import (
    BUTTON_STYLES,
    EMPTY_EMOJI_TEXT,
    _button,
    _style,
    _toggle_button,
    label,
)

log = logging.getLogger("voicebot")


def parse_ids(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split("/") if part.strip().isdigit()]


def _unique_ids(ids: list[int]) -> list[int]:
    return list(dict.fromkeys(ids))


def _env_ids() -> list[int]:
    return _unique_ids(parse_ids(os.environ.get("boT_NoTice", "")))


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


async def next_markup(btn_cycle, chat_id: int):
    index = await btn_cycle.advance(chat_id, len(BUTTON_NAMES))
    return build_specific_markup(index)


def build_intruder_markup(
    target_id: int,
    link_id: int | None = None,
    is_group_owner: bool = False,
) -> InlineKeyboardMarkup:
    resolved_link_id = link_id if link_id is not None else target_id
    owner_flag = "1" if is_group_owner else "0"
    allow = _button(
        label("intruder_allow"),
        "intruder_allow",
        f"intruder:allow:{target_id}:{resolved_link_id}:{owner_flag}",
        "primary",
    )
    deny = _button(
        label("intruder_deny"),
        "intruder_deny",
        f"intruder:deny:{target_id}:{resolved_link_id}:{owner_flag}",
        "danger",
    )
    return InlineKeyboardMarkup(inline_keyboard=[[allow, deny]])


def build_intruder_done_markup(
    user_id: int, text: str | None = None
) -> InlineKeyboardMarkup:
    return build_markup(text or EMPTY_EMOJI_TEXT, user_id, "primary")


def build_mode_markup(
    current_mode,
    lang_active,
    owner_id,
    mode_key,
    is_private,
    restrict_active=False,
    clean_active=False,
    show_backup=False,
) -> InlineKeyboardMarkup:
    buttons = {
        "voice": _button(
            label("mode_voice"),
            "mode_voice",
            f"toggle:voice|{owner_id}|{mode_key}",
            _style(current_mode == "voice"),
        ),
        "default": _button(
            label("mode_default"),
            "mode_default",
            f"default_menu|{owner_id}|{mode_key}",
            _style(current_mode == "default"),
        ),
        "animation": _button(
            label("mode_animation"),
            "mode_animation",
            f"animation_menu|{owner_id}|{mode_key}",
            _style(current_mode == "animation"),
        ),
        "note": _button(
            label("mode_note"),
            "mode_note",
            f"note_menu|{owner_id}|{mode_key}",
            _style(current_mode == "note"),
        ),
    }
    rows = []
    if is_private and show_backup:
        rows.append(
            [
                _button(
                    label("label_backup"),
                    "label_backup",
                    f"label_backup|{owner_id}|{mode_key}",
                    "primary",
                )
            ]
        )
    rows.extend(
        [
            [buttons["voice"], buttons["default"], buttons["note"]],
            [buttons["animation"]],
        ]
    )
    if is_private:
        rows.append(
            [
                _button(
                    label("mode_lang"),
                    "mode_lang",
                    f"lang|{owner_id}|{mode_key}",
                    _style(lang_active),
                ),
                _button(
                    label("clean"),
                    "clean",
                    f"clean_toggle|{owner_id}|{mode_key}",
                    _style(clean_active),
                ),
            ]
        )
    else:
        rows.append(
            [
                _button(
                    label("clean"),
                    "clean",
                    f"clean_toggle|{owner_id}|{mode_key}",
                    _style(clean_active),
                ),
                _button(
                    label("restrict"),
                    "restrict",
                    f"restrict_toggle|{owner_id}|{mode_key}",
                    _style(restrict_active),
                ),
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _two_option_markup(
    kind: str,
    is_active: bool,
    options: list[InlineKeyboardButton],
    owner_id,
    mode_key,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _toggle_button(
                    label("enable"),
                    label("disable"),
                    kind,
                    is_active,
                    owner_id,
                    mode_key,
                    "enable",
                    "disable",
                )
            ],
            options,
            [
                _button(
                    label("back"),
                    "back",
                    f"back:{kind}|{owner_id}|{mode_key}",
                    "success",
                )
            ],
        ]
    )


def build_default_markup(
    settings, owner_id, mode_key, is_active
) -> InlineKeyboardMarkup:
    is_video = settings.get("send_as", "document") == "video"
    key = "default_video" if is_video else "default_document"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _toggle_button(
                    label("enable"),
                    label("disable"),
                    "default",
                    is_active,
                    owner_id,
                    mode_key,
                    "enable",
                    "disable",
                )
            ],
            [
                _button(
                    label("back"),
                    "back",
                    f"back:default|{owner_id}|{mode_key}",
                    "success",
                ),
                _button(
                    label(key),
                    key,
                    f"default_toggle|{owner_id}|{mode_key}",
                    "danger" if is_video else "primary",
                ),
            ],
        ]
    )


def build_lang_markup(
    lang_active, current_code, owner_id, mode_key
) -> InlineKeyboardMarkup:
    options = [
        _button(
            label("lang_eng"),
            "lang_eng",
            f"setlang:en|{owner_id}|{mode_key}",
            _style(current_code == "en"),
        ),
        _button(
            label("lang_rus"),
            "lang_rus",
            f"setlang:ru|{owner_id}|{mode_key}",
            _style(current_code == "ru"),
        ),
    ]
    return _two_option_markup("lang", lang_active, options, owner_id, mode_key)


def build_merge_shortest_markup(
    user_id: int, active: bool = False
) -> InlineKeyboardMarkup:
    button = _button(
        label("merge_shortest"),
        "merge_shortest",
        f"merge_shortest:{user_id}",
        _style(active),
    )
    return InlineKeyboardMarkup(inline_keyboard=[[button]])
