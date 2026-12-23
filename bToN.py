import logging
import os

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bToN_dAd import BUTTON_STYLES, EMPTY_EMOJI_TEXT, LABEL_KEYS, _LABELS, _entry, _visible_text, emoji_id, label

log = logging.getLogger("voicebot")
_FIRST_ID_NAME: str | None = None


def style(flag: bool) -> str:
    return "primary" if flag else "danger"


def button(text, key, callback_data, btn_style=None) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        icon_custom_emoji_id=emoji_id(key),
        callback_data=callback_data,
        style=btn_style,
    )


def is_privacy_restricted_error(exc: Exception) -> bool:
    return isinstance(exc, TelegramBadRequest) and (
        "BUTTON_USER_PRIVACY_RESTRICTED" in str(exc)
    )


async def send_with_safe_markup(send_fn, *args, reply_markup=None, **kwargs):
    if reply_markup is None:
        return await send_fn(*args, **kwargs)
    try:
        return await send_fn(*args, reply_markup=reply_markup, **kwargs)
    except TelegramBadRequest as exc:
        if is_privacy_restricted_error(exc):
            return await send_fn(*args, **kwargs)
        raise


def parse_ids(raw: str) -> list[int]:
    return [int(part.strip()) for part in raw.split("/") if part.strip().isdigit()]


def _unique_ids(ids: list[int]) -> list[int]:
    return list(dict.fromkeys(ids))


def _env_ids() -> list[int]:
    return _unique_ids(parse_ids(os.environ.get("boT_NoTice", "")))


def _extract_chat_name(chat) -> str | None:
    for attr in ("full_name", "first_name", "title"):
        val = getattr(chat, attr, None)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


async def load_first_id_name(bot) -> str | None:
    global _FIRST_ID_NAME
    ids = _env_ids()
    if not ids:
        return None
    try:
        chat = await bot.get_chat(ids[0])
        resolved = _extract_chat_name(chat)
        if resolved:
            _FIRST_ID_NAME = resolved
            return resolved
    except Exception as exc:
        log.warning("failed to fetch first admin name (%s): %s", ids[0], exc)
    return _FIRST_ID_NAME


def get_first_id_name() -> str | None:
    return _FIRST_ID_NAME


def build_buttons(ids: list[int]) -> list[tuple[int, str | None, str]]:
    first_name = get_first_id_name()
    return [
        (
            user_id,
            first_name,
            BUTTON_STYLES[index % len(BUTTON_STYLES)],
        )
        for index, user_id in enumerate(_unique_ids(ids))
    ]


def build_markup(name: str, user_id: int, btn_style: str) -> InlineKeyboardMarkup:
    btn = InlineKeyboardButton(
        text=name, url=f"tg://user?id={user_id}", style=btn_style
    )
    return InlineKeyboardMarkup(inline_keyboard=[[btn]])


def build_specific_markup(index: int) -> InlineKeyboardMarkup | None:
    ids = _env_ids()
    name = get_first_id_name()
    if not ids or not name:
        return None
    user_id = ids[0]
    btn_style = BUTTON_STYLES[index % len(BUTTON_STYLES)]
    return build_markup(name, user_id, btn_style)


async def next_markup(btn_cycle, chat_id: int):
    index = await btn_cycle.advance(chat_id, len(BUTTON_STYLES))
    return build_specific_markup(index)


def build_intruder_markup(
    target_id: int,
    link_id: int | None = None,
    is_group_owner: bool = False,
) -> InlineKeyboardMarkup:
    resolved_link_id = link_id if link_id is not None else target_id
    owner_flag = "1" if is_group_owner else "0"
    allow = button(
        label("intruder_allow"),
        "intruder_allow",
        f"intruder:allow:{target_id}:{resolved_link_id}:{owner_flag}",
        "primary",
    )
    deny = button(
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


def _find_key(query_text: str, query_emoji: str | None = None) -> str | None:
    visible_query = _visible_text(query_text)
    empty_query = not visible_query
    if not visible_query and not query_emoji:
        if query_text == EMPTY_EMOJI_TEXT:
            for key in LABEL_KEYS:
                cur_text, cur_emoji, _ = _entry(key)
                if cur_emoji is None and cur_text == EMPTY_EMOJI_TEXT:
                    return key
        return None
    if query_emoji:
        for key in LABEL_KEYS:
            cur_text, cur_emoji, _ = _entry(key)
            if cur_emoji == query_emoji and _visible_text(cur_text) == visible_query:
                return key
        if empty_query:
            for key in LABEL_KEYS:
                if _entry(key)[1] == query_emoji:
                    return key
        return None
    if visible_query in LABEL_KEYS:
        return visible_query
    for key in LABEL_KEYS:
        cur_text, cur_emoji, _ = _entry(key)
        if cur_emoji is None and _visible_text(cur_text) == visible_query:
            return key
    for key, default_val in LABEL_KEYS.items():
        if _visible_text(_entry(key)[0]) == visible_query:
            return key
        if _visible_text(default_val) == visible_query:
            return key
    return None


def export_labels_payload() -> dict:
    payload = {}
    for key, default_val in LABEL_KEYS.items():
        text, emoji, fallback = _LABELS.get(key, (default_val, None, None))
        if text != default_val or emoji is not None:
            payload[key] = {
                "text": text,
                "emoji": emoji or "",
                "fallback": fallback or "",
            }
    return payload

