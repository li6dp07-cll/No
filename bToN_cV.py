from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from Reply import ARROW_LEFT, ARROW_RIGHT
from bToN import button, style
from bToN_dAd import emoji_id, label

_DEFAULT_ROWS = {
    "animation": [
        ["enable"],
        ["portrait", "landscape"],
        ["dimensions"],
        ["double_rotate", "flip", "reencode"],
    ],
    "note": [
        ["enable"],
        ["portrait", "landscape"],
        ["dimensions"],
        ["double_rotate", "flip", "crop_mute"],
        ["crop_bottom", "crop_alt", "crop_top"],
    ],
}


def _btn_display(kind: str, btn_id: str, settings: dict) -> tuple[str, str | None]:
    if btn_id == "crop_top":
        if kind == "note" and settings.get("crop_alt"):
            return ARROW_RIGHT, None
        return label("crop_top"), emoji_id("crop_top")
    if btn_id == "crop_bottom":
        if kind == "note" and settings.get("crop_alt"):
            return ARROW_LEFT, None
        return label("crop_bottom"), emoji_id("crop_bottom")
    return label(btn_id), emoji_id(btn_id)


def _feature_button(kind, btn_id, settings, owner_id, mode_key, is_active):
    if btn_id == "enable":
        return button(
            label("disable") if is_active else label("enable"),
            "disable" if is_active else "enable",
            f"toggle_state:{kind}|{owner_id}|{mode_key}",
            style(is_active),
        )
    if btn_id == "dimensions":
        return button(
            label("dimensions"),
            "dimensions",
            f"{kind}_dimensions_menu|{owner_id}|{mode_key}",
            "success" if settings.get("crop_ratio", "none") == "none" else "primary",
        )
    if btn_id in ("landscape", "portrait"):
        return button(
            label(btn_id),
            btn_id,
            f"{kind}_set:{btn_id}|{owner_id}|{mode_key}",
            style(settings[btn_id]),
        )
    if btn_id == "double_rotate":
        return button(
            label("double_rotate"),
            "double_rotate",
            f"{kind}_set:double_rotate|{owner_id}|{mode_key}",
            style(settings.get("double_rotate", False)),
        )
    if btn_id == "flip":
        return button(
            label("flip"),
            "flip",
            f"{kind}_set:flip|{owner_id}|{mode_key}",
            style(settings["flip_left"]),
        )
    if btn_id == "reencode":
        return button(
            label("reencode"),
            "reencode",
            f"{kind}_set:reencode|{owner_id}|{mode_key}",
            style(settings.get("reencode", True)),
        )
    if btn_id in ("crop_top", "crop_bottom"):
        crop_pos = settings.get("crop_pos", "center")
        pos = "top" if btn_id == "crop_top" else "bottom"
        callback = (
            f"{kind}_crop:{pos}|{owner_id}|{mode_key}"
            if kind == "animation"
            else f"note_crop:{pos}|{owner_id}|{mode_key}"
        )
        text, emoji = _btn_display(kind, btn_id, settings)
        return InlineKeyboardButton(
            text=text,
            icon_custom_emoji_id=emoji,
            callback_data=callback,
            style=style(crop_pos == pos),
        )
    if btn_id == "crop_alt":
        return button(
            label("crop_alt"),
            "crop_alt",
            f"note_alt|{owner_id}|{mode_key}",
            style(settings.get("crop_alt", False)),
        )
    if btn_id == "crop_mute":
        return button(
            label("crop_mute"),
            "crop_mute",
            f"note_mute|{owner_id}|{mode_key}",
            style(settings.get("mute_audio", False)),
        )
    return None


def build_feature_markup(
    kind, settings, owner_id, mode_key, is_active
) -> InlineKeyboardMarkup:
    rows = []
    for row in _DEFAULT_ROWS[kind]:
        buttons = []
        for btn_id in row:
            btn = _feature_button(
                kind, btn_id, settings, owner_id, mode_key, is_active
            )
            if btn is not None:
                buttons.append(btn)
        if buttons:
            rows.append(buttons)
    rows.append(
        [
            button(
                label("back"),
                "back",
                f"back:{kind}|{owner_id}|{mode_key}",
                "success",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_animation_markup(
    settings, owner_id, mode_key, is_active
) -> InlineKeyboardMarkup:
    return build_feature_markup(
        "animation", settings, owner_id, mode_key, is_active
    )


def build_animation_dimensions_markup(
    settings, owner_id, mode_key
) -> InlineKeyboardMarkup:
    return _feature_dimensions_markup(settings, owner_id, mode_key, "animation")


def build_note_markup(
    settings, owner_id, mode_key, is_active
) -> InlineKeyboardMarkup:
    return build_feature_markup("note", settings, owner_id, mode_key, is_active)


def build_note_dimensions_markup(settings, owner_id, mode_key) -> InlineKeyboardMarkup:
    return _feature_dimensions_markup(settings, owner_id, mode_key, "note")


def _feature_dimensions_markup(
    settings, owner_id, mode_key, prefix
) -> InlineKeyboardMarkup:
    crop_ratio = settings.get("crop_ratio", "none")
    rows = [
        [
            button(
                label(key),
                key,
                f"{prefix}_dim_ratio:{raw}|{owner_id}|{mode_key}",
                style(crop_ratio == ratio),
            )
            for key, raw, ratio in (
                ("dim_9_16", "9_16", "9:16"),
                ("dim_16_9", "16_9", "16:9"),
            )
        ]
    ]
    if prefix == "animation" and crop_ratio == "16:9":
        crop_pos = settings.get("crop_pos", "center")
        rows.append(
            [
                button(
                    label(f"crop_{pos}"),
                    f"crop_{pos}",
                    f"animation_crop:{pos}|{owner_id}|{mode_key}",
                    style(crop_pos == pos),
                )
                for pos in ("top", "bottom")
            ]
        )
    rows.append(
        [
            button(
                label("back"),
                "back",
                f"{prefix}_menu|{owner_id}|{mode_key}",
                "success",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
