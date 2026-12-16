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
    PORTRAIT,
)
from bToN import _style, _toggle_button

log = logging.getLogger("voicebot")

_LABELS = {
    "enable": ENABLE,
    "disable": DISABLE,
    "landscape": LANDSCAPE,
    "portrait": PORTRAIT,
    "double_rotate": DOUBLE_ROTATE,
    "flip": FLIP,
    "dimensions": DIMENSIONS,
    "crop_top": CROP_TOP,
    "crop_bottom": CROP_BOTTOM,
    "crop_alt": NOTE_CROP_ALT,
    "arrow_right": ARROW_RIGHT,
    "arrow_left": ARROW_LEFT,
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


def _label(btn_id):
    return _LABELS.get(btn_id)


def default_layout(kind: str) -> list[list[str]]:
    return [row[:] for row in _DEFAULT_LAYOUT[kind]]


def _btn_display(kind: str, btn_id: str, settings: dict) -> str:
    if btn_id == "crop_top":
        if kind == "note" and settings.get("crop_alt"):
            return ARROW_RIGHT
        return CROP_TOP
    if btn_id == "crop_bottom":
        if kind == "note" and settings.get("crop_alt"):
            return ARROW_LEFT
        return CROP_BOTTOM
    return _label(btn_id)


def _feature_button(
    kind, btn_id, settings, owner_id, mode_key, is_active, selected, edit_mode
):
    if edit_mode:
        style = "success" if btn_id == selected else "danger"
        return InlineKeyboardButton(
            text=_btn_display(kind, btn_id, settings),
            callback_data=f"layout_select:{kind}:{btn_id}|{owner_id}|{mode_key}",
            style=style,
        )
    if btn_id == "enable":
        return _toggle_button(DISABLE, ENABLE, kind, is_active, owner_id, mode_key)
    if btn_id == "dimensions":
        return InlineKeyboardButton(
            text=DIMENSIONS,
            callback_data=f"{kind}_dimensions_menu|{owner_id}|{mode_key}",
            style=(
                "success" if settings.get("crop_ratio", "none") == "none" else "primary"
            ),
        )
    if btn_id in ("landscape", "portrait"):
        return InlineKeyboardButton(
            text=_label(btn_id),
            callback_data=f"{kind}_set:{btn_id}|{owner_id}|{mode_key}",
            style=_style(settings[btn_id]),
        )
    if btn_id == "double_rotate":
        return InlineKeyboardButton(
            text=DOUBLE_ROTATE,
            callback_data=f"{kind}_set:double_rotate|{owner_id}|{mode_key}",
            style=_style(settings.get("double_rotate", False)),
        )
    if btn_id == "flip":
        return InlineKeyboardButton(
            text=FLIP,
            callback_data=f"{kind}_set:flip|{owner_id}|{mode_key}",
            style=_style(settings["flip_left"]),
        )
    if btn_id in ("crop_top", "crop_bottom"):
        crop_pos = settings.get("crop_pos", "center")
        pos = "top" if btn_id == "crop_top" else "bottom"
        callback = (
            f"{kind}_crop:{pos}|{owner_id}|{mode_key}"
            if kind == "animation"
            else f"note_crop:{pos}|{owner_id}|{mode_key}"
        )
        return InlineKeyboardButton(
            text=_btn_display(kind, btn_id, settings),
            callback_data=callback,
            style=_style(crop_pos == pos),
        )
    if btn_id == "crop_alt":
        return InlineKeyboardButton(
            text=NOTE_CROP_ALT,
            callback_data=f"note_alt|{owner_id}|{mode_key}",
            style=_style(settings.get("crop_alt", False)),
        )
    return None


def build_feature_markup(
    kind, settings, owner_id, mode_key, is_active, layout=None
) -> InlineKeyboardMarkup:
    layout = layout or default_layout(kind)
    rows = []
    for row in layout:
        buttons = []
        for btn_id in row:
            btn = _feature_button(
                kind, btn_id, settings, owner_id, mode_key, is_active, None, False
            )
            if btn is not None:
                buttons.append(btn)
        if buttons:
            rows.append(buttons)
    rows.append(
        [
            InlineKeyboardButton(
                text=LAYOUT_OPEN,
                callback_data=f"layout_open|{owner_id}|{mode_key}",
                style="primary",
            )
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text=LANG_BACK,
                callback_data=f"back:{kind}|{owner_id}|{mode_key}",
                style="success",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_layout_edit_markup(
    kind, settings, owner_id, mode_key, is_active, layout, selected, moved
) -> InlineKeyboardMarkup:
    rows = []
    for row in layout:
        buttons = []
        for btn_id in row:
            btn = _feature_button(
                kind, btn_id, settings, owner_id, mode_key, is_active, selected, True
            )
            if btn is not None:
                buttons.append(btn)
        if buttons:
            rows.append(buttons)
    rows.append(
        [
            InlineKeyboardButton(
                text=ARROW_RIGHT,
                callback_data=f"layout_move:right:{kind}|{owner_id}|{mode_key}",
                style="primary",
            ),
            InlineKeyboardButton(
                text=CROP_TOP,
                callback_data=f"layout_move:up:{kind}|{owner_id}|{mode_key}",
                style="primary",
            ),
            InlineKeyboardButton(
                text=CROP_BOTTOM,
                callback_data=f"layout_move:down:{kind}|{owner_id}|{mode_key}",
                style="primary",
            ),
            InlineKeyboardButton(
                text=ARROW_LEFT,
                callback_data=f"layout_move:left:{kind}|{owner_id}|{mode_key}",
                style="primary",
            ),
        ]
    )
    if selected and moved:
        rows.append(
            [
                InlineKeyboardButton(
                    text=LAYOUT_DONE,
                    callback_data=f"layout_done:{kind}|{owner_id}|{mode_key}",
                    style="primary",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text=LAYOUT_CANCEL,
                callback_data=f"layout_cancel:{kind}|{owner_id}|{mode_key}",
                style="danger",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_animation_markup(
    settings, owner_id, mode_key, is_active, layout=None
) -> InlineKeyboardMarkup:
    return build_feature_markup(
        "animation", settings, owner_id, mode_key, is_active, layout
    )


def build_animation_dimensions_markup(
    settings, owner_id, mode_key
) -> InlineKeyboardMarkup:
    return _feature_dimensions_markup(settings, owner_id, mode_key, "animation")


def build_note_markup(
    settings, owner_id, mode_key, is_active, layout=None
) -> InlineKeyboardMarkup:
    return build_feature_markup("note", settings, owner_id, mode_key, is_active, layout)


def build_note_dimensions_markup(settings, owner_id, mode_key) -> InlineKeyboardMarkup:
    return _feature_dimensions_markup(settings, owner_id, mode_key, "note")


def _feature_dimensions_markup(
    settings, owner_id, mode_key, prefix
) -> InlineKeyboardMarkup:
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
        ]
    ]
    if prefix == "animation":
        crop_pos = settings.get("crop_pos", "center")
        rows.append(
            [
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
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text=LANG_BACK,
                callback_data=f"{prefix}_menu|{owner_id}|{mode_key}",
                style="success",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
