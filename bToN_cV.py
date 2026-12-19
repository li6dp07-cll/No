import html
import json
import logging

from aiogram.types import InlineKeyboardButton

from Reply import (
    CLEAN_TOGGLE,
    CROP_BOTTOM,
    CROP_TOP,
    DEFAULT_SEND_DOCUMENT,
    DEFAULT_SEND_VIDEO,
    DIMENSIONS,
    DIM_9_16,
    DIM_16_9,
    DISABLE,
    DOUBLE_ROTATE,
    ENABLE,
    FLIP,
    INTRUDER_ALLOW,
    INTRUDER_DENY,
    LABEL_BACKUP_NAME,
    LABEL_BACKUP_TEXT,
    LABEL_CHANGE_KEYWORD,
    LABEL_NOT_FOUND,
    LABEL_PROMPT_KEY,
    LABEL_PROMPT_VALUE,
    LABEL_SAVED,
    LANDSCAPE,
    LANG_BACK,
    LANG_ENG,
    LANG_RUS,
    MERGE_SHORTEST,
    MODE_ANIMATION,
    MODE_DEFAULT,
    MODE_LANG,
    MODE_NOTE,
    MODE_VOICE,
    NOTE_CROP_ALT,
    NOTE_MUTE_ALT,
    PORTRAIT,
    RESTRICT_TOGGLE,
)

log = logging.getLogger("voicebot")

BUTTON_STYLES = ("primary", "success", "danger")
EMPTY_EMOJI_TEXT = "️"

LABEL_KEYS = {
    "mode_voice": MODE_VOICE,
    "mode_default": MODE_DEFAULT,
    "mode_animation": MODE_ANIMATION,
    "mode_note": MODE_NOTE,
    "mode_lang": MODE_LANG,
    "enable": ENABLE,
    "disable": DISABLE,
    "landscape": LANDSCAPE,
    "portrait": PORTRAIT,
    "double_rotate": DOUBLE_ROTATE,
    "flip": FLIP,
    "dimensions": DIMENSIONS,
    "dim_9_16": DIM_9_16,
    "dim_16_9": DIM_16_9,
    "crop_top": CROP_TOP,
    "crop_bottom": CROP_BOTTOM,
    "crop_alt": NOTE_CROP_ALT,
    "crop_mute": NOTE_MUTE_ALT,
    "clean": CLEAN_TOGGLE,
    "restrict": RESTRICT_TOGGLE,
    "default_document": DEFAULT_SEND_DOCUMENT,
    "default_video": DEFAULT_SEND_VIDEO,
    "lang_eng": LANG_ENG,
    "lang_rus": LANG_RUS,
    "back": LANG_BACK,
    "intruder_allow": INTRUDER_ALLOW,
    "intruder_deny": INTRUDER_DENY,
    "merge_shortest": MERGE_SHORTEST,
    "label_backup": LABEL_BACKUP_TEXT,
}

LABEL_STATE: dict[int, dict] = {}
_LABELS: dict[str, tuple[str, str | None, str | None]] = {
    key: (value, None, None) for key, value in LABEL_KEYS.items()
}


def _style(flag: bool) -> str:
    return "primary" if flag else "danger"


def _button(text, key, callback_data, style=None) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        icon_custom_emoji_id=emoji_id(key),
        callback_data=callback_data,
        style=style,
    )


def _toggle_button(
    label_on, label_off, field, flag, owner_id, mode_key, key_on, key_off
) -> InlineKeyboardButton:
    return _button(
        label_off if flag else label_on,
        key_off if flag else key_on,
        f"toggle_state:{field}|{owner_id}|{mode_key}",
        "primary" if flag else "danger",
    )


def _normalize_label_text(text: str, emoji: str | None) -> str:
    if emoji and not text.strip(EMPTY_EMOJI_TEXT):
        return EMPTY_EMOJI_TEXT
    return text


def label(key: str) -> str:
    text, emoji, _ = _LABELS.get(key, (LABEL_KEYS.get(key, key), None, None))
    return _normalize_label_text(text, emoji)


def emoji_id(key: str) -> str | None:
    return _LABELS.get(key, (None, None, None))[1]


def _extract_custom_emoji(message) -> tuple[str, str | None, str | None]:
    text = message.text or ""
    entities = message.entities or []
    encoded = text.encode("utf-16-le")
    for entity in entities:
        if entity.type == "custom_emoji":
            start = entity.offset * 2
            end = (entity.offset + entity.length) * 2
            prefix = encoded[:start].decode("utf-16-le")
            suffix = encoded[end:].decode("utf-16-le")
            clean = (prefix + suffix).strip()
            fallback = encoded[start:end].decode("utf-16-le") or None
            clean = _normalize_label_text(clean, entity.custom_emoji_id)
            return clean, entity.custom_emoji_id, fallback
    return text.strip(), None, None


def _format_label_html(
    text: str, emoji: str | None, fallback: str | None
) -> str:
    visible_text = text.strip(EMPTY_EMOJI_TEXT)
    escaped_text = html.escape(visible_text)
    if not emoji:
        return escaped_text
    glyph = html.escape(fallback or "⭐")
    tag = f'<tg-emoji emoji-id="{html.escape(emoji)}">{glyph}</tg-emoji>'
    return f"{tag} {escaped_text}" if escaped_text else tag


def _find_key(query_text: str, query_emoji: str | None = None) -> str | None:
    if query_text == EMPTY_EMOJI_TEXT and not query_emoji:
        for key, default_val in LABEL_KEYS.items():
            cur_text, cur_emoji, _ = _LABELS.get(key, (default_val, None, None))
            if cur_emoji is None and cur_text == EMPTY_EMOJI_TEXT:
                return key
        return None
    visible_query = query_text.strip(EMPTY_EMOJI_TEXT)
    if not visible_query and not query_emoji:
        return None
    if query_emoji:
        for key in LABEL_KEYS:
            cur_text, cur_emoji, _ = _LABELS.get(key, (None, None, None))
            cur_visible = (cur_text or "").strip(EMPTY_EMOJI_TEXT)
            if cur_emoji == query_emoji and cur_visible == visible_query:
                return key
        if not visible_query:
            for key in LABEL_KEYS:
                _, cur_emoji, _ = _LABELS.get(key, (None, None, None))
                if cur_emoji == query_emoji:
                    return key
        return None
    if visible_query in LABEL_KEYS:
        return visible_query
    for key in LABEL_KEYS:
        cur_text, cur_emoji, _ = _LABELS.get(key, (None, None, None))
        cur_visible = (cur_text or "").strip(EMPTY_EMOJI_TEXT)
        if cur_emoji is None and cur_visible == visible_query:
            return key
    for key, default_val in LABEL_KEYS.items():
        cur_text, _, _ = _LABELS.get(key, (None, None, None))
        cur_visible = (cur_text or "").strip(EMPTY_EMOJI_TEXT)
        if cur_visible == visible_query or default_val.strip(EMPTY_EMOJI_TEXT) == visible_query:
            return key
    return None


async def load_labels(labels) -> None:
    for key in LABEL_KEYS:
        text, emoji, fallback = await labels.get(key)
        if text is not None or emoji is not None:
            resolved = text if text is not None else LABEL_KEYS[key]
            _LABELS[key] = (
                _normalize_label_text(resolved, emoji),
                emoji,
                fallback,
            )


async def handle_label_change(message, bot, text, labels, owner_id) -> bool:
    user_id = message.from_user.id
    if user_id != owner_id or message.chat.type != "private":
        return False
    if text == LABEL_CHANGE_KEYWORD:
        LABEL_STATE[user_id] = {"step": "key"}
        await message.reply(LABEL_PROMPT_KEY)
        return True
    state = LABEL_STATE.get(user_id)
    if not state:
        return False
    if state["step"] == "key":
        clean_text, emoji, _ = _extract_custom_emoji(message)
        key = _find_key(clean_text, emoji)
        if key is None:
            LABEL_STATE.pop(user_id, None)
            await message.reply(LABEL_NOT_FOUND)
            return True
        state["key"] = key
        state["step"] = "value"
        await message.reply(LABEL_PROMPT_VALUE)
        return True
    if state["step"] == "value":
        clean_text, emoji, fallback = _extract_custom_emoji(message)
        old_text, old_emoji, old_fallback = _LABELS.get(
            state["key"], (LABEL_KEYS.get(state["key"], state["key"]), None, None)
        )
        old_display = _format_label_html(old_text, old_emoji, old_fallback)
        new_display = _format_label_html(clean_text, emoji, fallback)
        await labels.set(state["key"], clean_text, emoji, fallback)
        _LABELS[state["key"]] = (clean_text, emoji, fallback)
        await message.reply(
            LABEL_SAVED.format(old_display, new_display),
            parse_mode="HTML",
        )
        LABEL_STATE.pop(user_id, None)
        return True
    return False


def export_labels_bytes() -> bytes:
    payload = {}
    for key, default_val in LABEL_KEYS.items():
        text, emoji, fallback = _LABELS.get(key, (default_val, None, None))
        if text != default_val or emoji is not None:
            payload[key] = {
                "text": text,
                "emoji": emoji or "",
                "fallback": fallback or "",
            }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


async def apply_labels_backup(raw: bytes, labels) -> bool:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, TypeError):
        return False
    if not isinstance(data, dict):
        return False
    for key, default_val in LABEL_KEYS.items():
        entry = data.get(key)
        if isinstance(entry, dict):
            raw_text = entry.get("text")
            raw_emoji = entry.get("emoji")
            raw_fallback = entry.get("fallback")
            emoji = raw_emoji if isinstance(raw_emoji, str) and raw_emoji else None
            fallback = (
                raw_fallback if isinstance(raw_fallback, str) and raw_fallback else None
            )
            base_text = raw_text if isinstance(raw_text, str) else default_val
            norm_text = _normalize_label_text(base_text, emoji)
            await labels.set(key, norm_text, emoji, fallback)
            _LABELS[key] = (norm_text, emoji, fallback)
        elif key in data and data[key] is None:
            await labels.set(key, default_val, None, None)
            _LABELS[key] = (default_val, None, None)
    return True
