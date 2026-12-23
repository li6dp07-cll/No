import html
import unicodedata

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
    LABEL_BACKUP_TEXT,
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

BUTTON_STYLES = ("primary", "success", "danger")
EMPTY_EMOJI_TEXT = "️"
_EMOJI_VARIATION_SELECTORS = (0x200D, 0xFE0F, 0x20E3)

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

_LABELS: dict[str, tuple[str, str | None, str | None]] = {
    key: (value, None, None) for key, value in LABEL_KEYS.items()
}


def _is_standard_emoji_char(ch: str) -> bool:
    code = ord(ch)
    if code in _EMOJI_VARIATION_SELECTORS:
        return True
    if (
        0x1F1E6 <= code <= 0x1FAFF
        or 0x2600 <= code <= 0x27BF
        or 0x2300 <= code <= 0x23FF
    ):
        return True
    return unicodedata.category(ch) == "So" and code > 0x2000


def _has_standard_emoji(text: str) -> bool:
    return any(_is_standard_emoji_char(ch) for ch in text)


def _strip_standard_emoji(text: str) -> str:
    return "".join(ch for ch in text if not _is_standard_emoji_char(ch))


def _normalize_label_text(text: str, emoji: str | None) -> str:
    if emoji and not text.strip(EMPTY_EMOJI_TEXT):
        return EMPTY_EMOJI_TEXT
    return text


def _entry(key: str) -> tuple[str, str | None, str | None]:
    return _LABELS.get(key, (LABEL_KEYS.get(key, key), None, None))


def label(key: str) -> str:
    text, emoji, _ = _entry(key)
    return _normalize_label_text(text, emoji)


def emoji_id(key: str) -> str | None:
    return _entry(key)[1]


def get_label_entry(key: str) -> tuple[str, str | None, str | None]:
    return _entry(key)


def set_label_cache(key: str, text: str, emoji: str | None, fallback: str | None) -> None:
    _LABELS[key] = (text, emoji, fallback)


def _extract_custom_emoji(
    message,
) -> tuple[str, str | None, str | None] | None:
    text = message.text or ""
    encoded = text.encode("utf-16-le")
    for entity in message.entities or []:
        if entity.type != "custom_emoji" or not entity.custom_emoji_id:
            continue
        start = entity.offset * 2
        end = (entity.offset + entity.length) * 2
        prefix = encoded[:start].decode("utf-16-le")
        suffix = encoded[end:].decode("utf-16-le")
        remaining = (prefix + suffix).strip()
        fallback = encoded[start:end].decode("utf-16-le") or None
        clean = _normalize_label_text(remaining, entity.custom_emoji_id)
        return clean, entity.custom_emoji_id, fallback
    stripped = text.strip()
    if not stripped:
        return None
    if _has_standard_emoji(stripped) and not _strip_standard_emoji(stripped).strip():
        return EMPTY_EMOJI_TEXT, None, None
    return stripped, None, None


def _visible_text(text: str | None) -> str:
    raw = (text or "").strip(EMPTY_EMOJI_TEXT).strip()
    if not _has_standard_emoji(raw):
        return raw
    stripped = _strip_standard_emoji(raw).strip()
    return stripped or EMPTY_EMOJI_TEXT


def _format_label_html(
    text: str, emoji: str | None, fallback: str | None
) -> str:
    visible_text = text.strip(EMPTY_EMOJI_TEXT)
    escaped_text = html.escape(visible_text)
    if not emoji:
        return escaped_text
    glyph = html.escape(fallback or EMPTY_EMOJI_TEXT)
    tag = f'<tg-emoji emoji-id="{html.escape(emoji)}">{glyph}</tg-emoji>'
    return f"{tag} {escaped_text}" if escaped_text else tag


def _find_key(query_text: str, query_emoji: str | None = None) -> str | None:
    visible_query = _visible_text(query_text)
    empty_query = visible_query == EMPTY_EMOJI_TEXT or not visible_query
    if empty_query and not query_emoji:
        return None
    if query_emoji:
        matches = [
            key
            for key in LABEL_KEYS
            if _entry(key)[1] == query_emoji
            and _visible_text(_entry(key)[0]) == visible_query
        ]
        if matches:
            return matches[0]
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