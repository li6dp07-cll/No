from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bToN import button, style
from bToN_dAd import label


def _toggle_button(
    label_on, label_off, field, flag, owner_id, mode_key, key_on, key_off
) -> InlineKeyboardButton:
    return button(
        label_off if flag else label_on,
        key_off if flag else key_on,
        f"toggle_state:{field}|{owner_id}|{mode_key}",
        "primary" if flag else "danger",
    )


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
        "voice": button(
            label("mode_voice"),
            "mode_voice",
            f"toggle:voice|{owner_id}|{mode_key}",
            style(current_mode == "voice"),
        ),
        "default": button(
            label("mode_default"),
            "mode_default",
            f"default_menu|{owner_id}|{mode_key}",
            style(current_mode == "default"),
        ),
        "animation": button(
            label("mode_animation"),
            "mode_animation",
            f"animation_menu|{owner_id}|{mode_key}",
            style(current_mode == "animation"),
        ),
        "note": button(
            label("mode_note"),
            "mode_note",
            f"note_menu|{owner_id}|{mode_key}",
            style(current_mode == "note"),
        ),
    }
    rows = []
    if is_private and show_backup:
        rows.append(
            [
                button(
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
                button(
                    label("mode_lang"),
                    "mode_lang",
                    f"lang|{owner_id}|{mode_key}",
                    style(lang_active),
                ),
                button(
                    label("clean"),
                    "clean",
                    f"clean_toggle|{owner_id}|{mode_key}",
                    style(clean_active),
                ),
            ]
        )
    else:
        rows.append(
            [
                button(
                    label("clean"),
                    "clean",
                    f"clean_toggle|{owner_id}|{mode_key}",
                    style(clean_active),
                ),
                button(
                    label("restrict"),
                    "restrict",
                    f"restrict_toggle|{owner_id}|{mode_key}",
                    style(restrict_active),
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
                button(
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
                button(
                    label("back"),
                    "back",
                    f"back:default|{owner_id}|{mode_key}",
                    "success",
                ),
                button(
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
        button(
            label("lang_eng"),
            "lang_eng",
            f"setlang:en|{owner_id}|{mode_key}",
            style(current_code == "en"),
        ),
        button(
            label("lang_rus"),
            "lang_rus",
            f"setlang:ru|{owner_id}|{mode_key}",
            style(current_code == "ru"),
        ),
    ]
    return _two_option_markup("lang", lang_active, options, owner_id, mode_key)


def build_merge_shortest_markup(
    user_id: int, active: bool = False
) -> InlineKeyboardMarkup:
    btn = button(
        label("merge_shortest"),
        "merge_shortest",
        f"merge_shortest:{user_id}",
        style(active),
    )
    return InlineKeyboardMarkup(inline_keyboard=[[btn]])
