from aiogram.utils.keyboard import InlineKeyboardBuilder

from Reply import (
    ACTIVATE,
    ANIM,
    BACK,
    DEACTIVATE,
    DEFAULT,
    DIM,
    DOC,
    DOWN,
    ENG,
    FLIP,
    LANG,
    LEFT,
    MUTE,
    OWNER_NAMES,
    P16_9,
    P9_16,
    RIGHT,
    RUS,
    SIDE,
    UP,
    VIDEO,
    VNOTE,
    VOICE,
)

BUTTONS = (VNOTE, VOICE, ANIM, DEFAULT, LANG)
SUBMENU = (VNOTE, DEFAULT, ANIM)
CALLS = BUTTONS + (
    ACTIVATE,
    DEACTIVATE,
    DOC,
    VIDEO,
    BACK,
    UP,
    SIDE,
    DOWN,
    FLIP,
    LEFT,
    RIGHT,
    ENG,
    RUS,
    DIM,
    P16_9,
    P9_16,
    MUTE,
)
MOVE = (LEFT, FLIP, RIGHT)
FMT = {VNOTE: ((UP, SIDE, DOWN), MOVE), ANIM: (MOVE, (SIDE,))}
GROUPS = ((UP, DOWN), (LEFT, RIGHT))
FMTS = {UP, SIDE, DOWN, FLIP, LEFT, RIGHT}
LANG_BUTTONS = (ENG, RUS)
OWNER_COLORS = ("success", "danger", "primary")


def switch_mode(active, previous, pressed):
    if pressed != active:
        return pressed, active
    return previous or VOICE, None


def build_owner_markup(state, links):
    if not links:
        return None
    name = OWNER_NAMES[int(state["owner_name_idx"]) % len(OWNER_NAMES)]
    color = OWNER_COLORS[int(state["owner_color_idx"]) % len(OWNER_COLORS)]
    link_idx = int(state["owner_link_idx"]) % len(links)
    url = f"tg://user?id={links[link_idx]}"
    kb = InlineKeyboardBuilder()
    kb.button(text=name, url=url, style=color)
    return kb.as_markup()


def build_modes(active=VNOTE, lang="0"):
    kb = InlineKeyboardBuilder()
    for text in BUTTONS:
        if text == LANG:
            style = "success" if lang == "1" else "danger"
        else:
            style = "primary" if text == active else "danger"
        kb.button(text=text, callback_data=text, style=style)
    return kb.adjust(3, 2).as_markup()


def build_submenu(menu, state):
    enabled = menu == state["active"]
    video = state["video"] == "1" if menu == DEFAULT else None
    on = get_formats(state, menu)
    fmt = FMT.get(menu, ())
    lang = state.get("lang", "en")
    lang_on = state.get("lang_on", "0")
    ratio = state.get("ratio", "")
    if menu == LANG:
        rows = [
            [(DEACTIVATE, "primary") if lang_on == "1" else (ACTIVATE, "danger")],
            [(ENG, "primary" if lang_on == "1" and lang == "en" else "danger")],
            [(RUS, "primary" if lang_on == "1" and lang == "ru" else "danger")],
            [(BACK, "success")],
        ]
    elif menu == DIM:
        rows = [
            [
                (P16_9, "primary" if ratio == "16:9" else "danger"),
                (P9_16, "primary" if ratio == "9:16" else "danger"),
            ],
            [
                (UP, "primary" if UP in get_formats(state, ANIM) else "danger"),
                (DOWN, "primary" if DOWN in get_formats(state, ANIM) else "danger"),
            ],
            [(BACK, "success")],
        ]
    else:
        rows = [[(DEACTIVATE, "primary") if enabled else (ACTIVATE, "danger")]]
        if video is not None:
            rows.append([(VIDEO if video else DOC, "primary")])
        if menu == VNOTE:
            rows.append([(MUTE, "primary" if MUTE in on else "danger")])
        rows += [[(t, "primary" if t in on else "danger") for t in row] for row in fmt]
        if menu == ANIM:
            rows.append([(DIM, "primary" if ratio else "success")])
        rows.append([(BACK, "success")])
    kb = InlineKeyboardBuilder()
    for text, style in (b for row in rows for b in row):
        kb.button(text=text, callback_data=f"{menu}:{text}", style=style)
    return kb.adjust(*map(len, rows)).as_markup()


def get_formats(state, menu):
    raw = state.get(f"fmt:{menu}", "")
    return {v for v in raw.split(",") if v}


def toggle_format(on, pressed):
    if pressed in on:
        return on - {pressed}
    mates = next((g for g in GROUPS if pressed in g), ())
    return (on - set(mates)) | {pressed}


def build_keyboard(state, menu):
    if not menu:
        return build_modes(state["active"], state.get("lang_on", "0"))
    return build_submenu(menu, state)
