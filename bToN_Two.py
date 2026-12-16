import logging

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from Reply import (
    ARROW_LEFT,
    ARROW_RIGHT,
    CROP_BOTTOM,
    CROP_TOP,
    DIMENSIONS,
    DIM_9_16,
    DIM_16_9,
    DISABLE,
    DOUBLE_ROTATE,
    ENABLE,
    FLIP,
    LANDSCAPE,
    LANG_BACK,
    LAYOUT_CANCEL,
    LAYOUT_DONE,
    LAYOUT_OPEN,
    NOTE_CROP_ALT,
    NOTE_CROP_LEFT,
    NOTE_CROP_RIGHT,
    PORTRAIT,
)
from bToN import _style, _toggle_button

log = logging.getLogger("voicebot")

_BTN_LABELS = {
    "animation": {
        "enable": (ENABLE, DISABLE),
        "landscape": LANDSCAPE,
        "portrait": PORTRAIT,
        "double_rotate": DOUBLE_ROTATE,
        "flip": FLIP,
        "dimensions": DIMENSIONS,
        "crop_top": CROP_TOP,
        "crop_bottom": CROP_BOTTOM,
    },
    "note": {
        "enable": (ENABLE, DISABLE),
        "landscape": LANDSCAPE,
        "portrait": PORTRAIT,
        "double_rotate": DOUBLE_ROTATE,
        "flip": FLIP,
        "dimensions": DIMENSIONS,
        "crop_top": CROP_TOP,
        "crop_bottom": CROP_BOTTOM,
        "crop_alt": NOTE_CROP_ALT,
    },
}

_DEFAULT_LAYOUT = {
    "animation": [
        ["dimensions"],
        ["portrait", "enable", "landscape"],
        ["double_rotate", "flip"],
        ["crop_bottom", "crop_top"],
    ],
    "note": [
        ["dimensions"],
        ["portrait", "enable", "landscape"],
        ["double_rotate", "flip"],
        ["crop_bottom", "crop_alt", "crop_top"],
    ],
}

_CROP_CALLBACKS = {
    ("animation", "crop_top"): "animation_crop:top",
    ("animation", "crop_bottom"): "animation_crop:bottom",
    ("note", "crop_top"): "note_crop:top",
    ("note", "crop_bottom"): "note_crop:bottom",
}

_CROP_POS = {"crop_top": "top", "crop_bottom": "bottom"}


def default_layout(kind: str) -> list[list[str]]:
    return [row[:] for row in _DEFAULT_LAYOUT[kind]]


def _btn_display(kind: str, btn_id: str, settings: dict) -> str:
    labels = _BTN_LABELS[kind]
    if btn_id == "crop_top":
        if kind == "note" and settings.get("crop_alt"):
            return NOTE_CROP_RIGHT
        return labels["crop_top"]
    if btn_id == "crop_bottom":
        if kind == "note" and settings.get("crop_alt"):
            return NOTE_CROP_LEFT
        return labels["crop_bottom"]
    if btn_id == "enable":
        return labels["enable"][0]
    return labels[btn_id]


def _feature_button(
    kind: str,
    btn_id: str,
    settings: dict,
    owner_id: int,
    mode_key: str,
    is_active: bool,
    selected: str | None,
    edit_mode: bool,
) -> InlineKeyboardButton:
    if edit_mode:
        if btn_id == selected:
            style = "success"
        else:
            style = "danger"
        return InlineKeyboardButton(
            text=_btn_display(kind, btn_id, settings),
            callback_data=f"layout_select:{btn_id}|{owner_id}|{mode_key}",
            style=style,
        )

    labels = _BTN_LABELS[kind]

    if btn_id == "enable":
        enable_label, disable_label = labels["enable"]
        return _toggle_button(disable_label, enable_label, kind, is_active, owner_id, mode_key)

    if btn_id == "dimensions":
        return InlineKeyboardButton(
            text=labels["dimensions"],
            callback_data=f"{kind}_dimensions_menu|{owner_id}|{mode_key}",
            style="success" if settings.get("crop_ratio", "none") == "none" else "primary",
        )

    if btn_id in ("landscape", "portrait"):
        return InlineKeyboardButton(
            text=labels[btn_id],
            callback_data=f"{kind}_set:{btn_id}|{owner_id}|{mode_key}",
            style=_style(settings[btn_id]),
        )

    if btn_id == "double_rotate":
        return InlineKeyboardButton(
            text=labels[btn_id],
            callback_data=f"{kind}_set:double_rotate|{owner_id}|{mode_key}",
            style=_style(settings.get("double_rotate", False)),
        )

    if btn_id == "flip":
        return InlineKeyboardButton(
            text=labels[btn_id],
            callback_data=f"{kind}_set:flip|{owner_id}|{mode_key}",
            style=_style(settings["flip_left"]),
        )

    if btn_id in ("crop_top", "crop_bottom"):
        crop_pos = settings.get("crop_pos", "center")
        pos = _CROP_POS[btn_id]
        callback_head = _CROP_CALLBACKS[(kind, btn_id)]
        return InlineKeyboardButton(
            text=_btn_display(kind, btn_id, settings),
            callback_data=f"{callback_head}|{owner_id}|{mode_key}",
            style=_style(crop_pos == pos),
        )

    if btn_id == "crop_alt":
        return InlineKeyboardButton(
            text=labels["crop_alt"],
            callback_data=f"note_alt|{owner_id}|{mode_key}",
            style=_style(settings.get("crop_alt", False)),
        )

    return InlineKeyboardButton(text="?", callback_data="noop|0|0", style="danger")


def _build_rows(
    kind: str,
    settings: dict,
    owner_id: int,
    mode_key: str,
    is_active: bool,
    layout: list[list[str]],
    selected: str | None,
    edit_mode: bool,
) -> list[list[InlineKeyboardButton]]:
    rows: list[list[InlineKeyboardButton]] = []
    for row in layout:
        buttons = [
            _feature_button(kind, btn_id, settings, owner_id, mode_key, is_active, selected, edit_mode)
            for btn_id in row
        ]
        if buttons:
            rows.append(buttons)
    return rows


def build_feature_markup(
    kind: str,
    settings: dict,
    owner_id: int,
    mode_key: str,
    is_active: bool,
    layout: list[list[str]] | None = None,
) -> InlineKeyboardMarkup:
    resolved = layout or default_layout(kind)
    rows = _build_rows(kind, settings, owner_id, mode_key, is_active, resolved, None, False)
    rows.append([InlineKeyboardButton(
        text=LAYOUT_OPEN,
        callback_data=f"layout_open|{owner_id}|{mode_key}",
        style="primary",
    )])
    rows.append([InlineKeyboardButton(
        text=LANG_BACK,
        callback_data=f"back:{kind}|{owner_id}|{mode_key}",
        style="success",
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_layout_edit_markup(
    kind: str,
    settings: dict,
    owner_id: int,
    mode_key: str,
    is_active: bool,
    layout: list[list[str]],
    selected: str | None,
    moved: bool,
) -> InlineKeyboardMarkup:
    rows = _build_rows(kind, settings, owner_id, mode_key, is_active, layout, selected, True)
    rows.append([
        InlineKeyboardButton(text=ARROW_RIGHT, callback_data=f"layout_move:right|{owner_id}|{mode_key}", style="primary"),
        InlineKeyboardButton(text=CROP_TOP, callback_data=f"layout_move:up|{owner_id}|{mode_key}", style="primary"),
        InlineKeyboardButton(text=CROP_BOTTOM, callback_data=f"layout_move:down|{owner_id}|{mode_key}", style="primary"),
        InlineKeyboardButton(text=ARROW_LEFT, callback_data=f"layout_move:left|{owner_id}|{mode_key}", style="primary"),
    ])
    if selected and moved:
        rows.append([InlineKeyboardButton(
            text=LAYOUT_DONE,
            callback_data=f"layout_done|{owner_id}|{mode_key}",
            style="primary",
        )])
    rows.append([InlineKeyboardButton(
        text=LAYOUT_CANCEL,
        callback_data=f"layout_cancel|{owner_id}|{mode_key}",
        style="danger",
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_animation_markup(
    settings: dict,
    owner_id: int,
    mode_key: str,
    is_active: bool,
    layout: list[list[str]] | None = None,
) -> InlineKeyboardMarkup:
    return build_feature_markup("animation", settings, owner_id, mode_key, is_active, layout)


def build_animation_dimensions_markup(settings: dict, owner_id: int, mode_key: str) -> InlineKeyboardMarkup:
    return _feature_dimensions_markup(settings, owner_id, mode_key, "animation")


def build_note_markup(
    settings: dict,
    owner_id: int,
    mode_key: str,
    is_active: bool,
    layout: list[list[str]] | None = None,
) -> InlineKeyboardMarkup:
    return build_feature_markup("note", settings, owner_id, mode_key, is_active, layout)


def build_note_dimensions_markup(settings: dict, owner_id: int, mode_key: str) -> InlineKeyboardMarkup:
    return _feature_dimensions_markup(settings, owner_id, mode_key, "note")


def _feature_dimensions_markup(settings: dict, owner_id: int, mode_key: str, prefix: str) -> InlineKeyboardMarkup:
    crop_ratio = settings.get("crop_ratio", "none")
    rows = [
        [
            InlineKeyboardButton(
                text=DIM_9_16,
                callback_data=f"{prefix}_dim_ratio:9_16|{owner_id}|{mode_key}",
                style=_style(crop_ratio == "9:16"),
            ),
            InlineKeyboardButton(
                text=DIM_16_9,
                callback_data=f"{prefix}_dim_ratio:16_9|{owner_id}|{mode_key}",
                style=_style(crop_ratio == "16:9"),
            ),
        ],
    ]
    if prefix == "animation":
        crop_pos = settings.get("crop_pos", "center")
        rows.append([
            InlineKeyboardButton(
                text=CROP_TOP,
                callback_data=f"animation_crop:top|{owner_id}|{mode_key}",
                style=_style(crop_pos == "top"),
            ),
            InlineKeyboardButton(
                text=CROP_BOTTOM,
                callback_data=f"animation_crop:bottom|{owner_id}|{mode_key}",
                style=_style(crop_pos == "bottom"),
            ),
        ])
    rows.append([InlineKeyboardButton(text=LANG_BACK, callback_data=f"{prefix}_menu|{owner_id}|{mode_key}", style="success")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
