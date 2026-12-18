import logging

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
    LABEL_CHANGE_KEYWORD,
    LABEL_NOT_FOUND,
    LABEL_PROMPT_KEY,
    LABEL_PROMPT_VALUE,
    LABEL_SAVED,
    LANDSCAPE,
    LANG_BACK,
    LANG_ENG,
    LANG_RUS,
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
}

LABEL_STATE: dict[int, dict] = {}
_LABELS: dict[str, tuple[str, str | None]] = {
    key: (value, None) for key, value in LABEL_KEYS.items()
}


def label(key: str) -> str:
    return _LABELS.get(key, (LABEL_KEYS.get(key, key), None))[0]


def emoji_id(key: str) -> str | None:
    return _LABELS.get(key, (None, None))[1]


def _extract_custom_emoji(message) -> tuple[str, str | None]:
    text = message.text or ""
    entities = message.entities or []
    for entity in entities:
        if entity.type == "custom_emoji":
            start = entity.offset
            end = start + entity.length
            clean = (text[:start] + text[end:]).strip()
            return clean, entity.custom_emoji_id
    return text.strip(), None


def _find_key(value: str) -> str | None:
    value = value.strip()
    if value in LABEL_KEYS:
        return value
    for key in LABEL_KEYS:
        if label(key) == value:
            return key
    return None


async def load_labels(labels) -> None:
    for key in LABEL_KEYS:
        text, emoji = await labels.get(key)
        if text is not None or emoji is not None:
            _LABELS[key] = (text if text is not None else LABEL_KEYS[key], emoji)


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
        clean_text, emoji = _extract_custom_emoji(message)
        key = _find_key(clean_text) or _find_key(emoji or "")
        if key is None:
            await message.reply(LABEL_NOT_FOUND)
            return True
        state["key"] = key
        state["step"] = "value"
        await message.reply(LABEL_PROMPT_VALUE)
        return True
    if state["step"] == "value":
        clean_text, emoji = _extract_custom_emoji(message)
        old_label = label(state["key"])
        await labels.set(state["key"], clean_text, emoji)
        _LABELS[state["key"]] = (clean_text, emoji)
        display = clean_text or emoji or ""
        await message.reply(LABEL_SAVED.format(old_label, display))
        LABEL_STATE.pop(user_id, None)
        return True
    return False