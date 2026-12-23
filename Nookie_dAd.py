import html
import json
import re

from MesSA_dAd import BOT_MSG_KEYS, send_bot_msg
from Reply import (
    ADMIN_MEDIA_KEYWORD,
    ADMIN_MEDIA_TYPE_EMOJI,
    ADMIN_MEDIA_TYPE_PHOTO,
    ADMIN_MEDIA_TYPE_STICKER,
    LABEL_CHANGE_KEYWORD,
    MEDIA_ANIMATION,
    MEDIA_AUDIO,
    MEDIA_NOTE,
    MEDIA_VIDEO,
)
from bToN_dAd import (
    LABEL_KEYS,
    _extract_custom_emoji,
    _find_key,
    _format_label_html,
    _normalize_label_text,
    export_labels_payload,
    get_label_entry,
    set_label_cache,
)
from cAsH import VALID_ADMIN_MEDIA_KINDS, VALID_BOT_MSG_KINDS
from cAsH_dAd import (
    ADMIN_MEDIA_STATE,
    LABEL_STATE,
    MSG_STATE,
    export_bot_msgs_payload,
    get_admin_media,
    get_tracked_msg_key,
    iter_bot_msg_cache,
    pop_bot_msg_cache,
    reset_label_state,
    set_admin_media_cache,
    set_bot_msg_cache,
)

_ENTITY_TAGS = {
    "bold": ("<b>", "</b>"),
    "italic": ("<i>", "</i>"),
    "underline": ("<u>", "</u>"),
    "strikethrough": ("<s>", "</s>"),
    "code": ("<code>", "</code>"),
    "pre": ("<pre>", "</pre>"),
    "spoiler": ("<tg-spoiler>", "</tg-spoiler>"),
}


def _extract_only_custom_emojis_html(message) -> str | None:
    text = message.text or ""
    entities = [
        entity
        for entity in (message.entities or [])
        if entity.type == "custom_emoji" and entity.custom_emoji_id
    ]
    if not entities or not text.strip():
        return None
    entities.sort(key=lambda item: item.offset)
    encoded = text.encode("utf-16-le")
    total_units = len(encoded) // 2
    cursor = 0
    parts: list[str] = []
    for entity in entities:
        start_unit = entity.offset
        end_unit = entity.offset + entity.length
        if start_unit < cursor or end_unit > total_units:
            return None
        between = encoded[cursor * 2 : start_unit * 2].decode("utf-16-le")
        if between.strip():
            return None
        parts.append(html.escape(between))
        glyph = encoded[start_unit * 2 : end_unit * 2].decode("utf-16-le")
        emoji_id_val = html.escape(entity.custom_emoji_id)
        parts.append(
            f'<tg-emoji emoji-id="{emoji_id_val}">{html.escape(glyph)}</tg-emoji>'
        )
        cursor = end_unit
    tail = encoded[cursor * 2 :].decode("utf-16-le")
    if tail.strip():
        return None
    parts.append(html.escape(tail))
    return "".join(parts)


def _to_html_template(raw: str, entities) -> tuple[str, int] | None:
    if not raw or not raw.strip():
        return "", 0
    without_pairs = raw.replace("{}", "")
    if "{" in without_pairs or "}" in without_pairs:
        return None
    slot_count = raw.count("{}")
    encoded = raw.encode("utf-16-le")
    total_units = len(encoded) // 2
    sorted_entities = sorted(
        entities or (), key=lambda item: (item.offset, -item.length)
    )
    cursor = 0
    parts: list[str] = []
    for entity in sorted_entities:
        start_unit = entity.offset
        end_unit = entity.offset + entity.length
        if start_unit < cursor or end_unit > total_units:
            continue
        if start_unit > cursor:
            plain = encoded[cursor * 2 : start_unit * 2].decode("utf-16-le")
            parts.append(html.escape(plain, quote=False))
        segment = encoded[start_unit * 2 : end_unit * 2].decode("utf-16-le")
        escaped_seg = html.escape(segment, quote=False)
        etype = entity.type
        if etype == "custom_emoji" and getattr(entity, "custom_emoji_id", None):
            eid = html.escape(entity.custom_emoji_id)
            parts.append(f'<tg-emoji emoji-id="{eid}">{escaped_seg}</tg-emoji>')
        elif etype == "text_link" and getattr(entity, "url", None):
            href = html.escape(entity.url)
            parts.append(f'<a href="{href}">{escaped_seg}</a>')
        elif etype in _ENTITY_TAGS:
            open_tag, close_tag = _ENTITY_TAGS[etype]
            parts.append(f"{open_tag}{escaped_seg}{close_tag}")
        else:
            parts.append(escaped_seg)
        cursor = end_unit
    if cursor < total_units:
        tail = encoded[cursor * 2 :].decode("utf-16-le")
        parts.append(html.escape(tail, quote=False))
    rendered = "".join(parts)
    if slot_count:
        try:
            rendered.format(*(["X"] * slot_count))
        except Exception:
            return None
    return rendered, slot_count


def _extract_bot_msg_payload(message) -> tuple[dict, int] | None:
    caption_raw = message.caption or ""
    caption_parsed = _to_html_template(caption_raw, message.caption_entities)
    if caption_parsed is None:
        return None
    caption_html, caption_slots = caption_parsed
    spoiler = bool(getattr(message, "has_media_spoiler", False))
    if message.sticker:
        return (
            {
                "kind": "sticker",
                "file_id": message.sticker.file_id,
                "text": "",
                "raw": "",
                "spoiler": False,
                "slots": 0,
            },
            0,
        )
    if message.video_note:
        return (
            {
                "kind": "video_note",
                "file_id": message.video_note.file_id,
                "text": "",
                "raw": "",
                "spoiler": False,
                "slots": 0,
            },
            0,
        )
    media_fields = (
        ("voice", message.voice, False),
        ("audio", message.audio, False),
        ("document", message.document, False),
        ("animation", message.animation, spoiler),
        ("video", message.video, spoiler),
        ("photo", message.photo[-1] if message.photo else None, spoiler),
    )
    for kind, media_obj, media_spoiler in media_fields:
        if media_obj:
            return (
                {
                    "kind": kind,
                    "file_id": media_obj.file_id,
                    "text": caption_html,
                    "raw": caption_raw,
                    "spoiler": media_spoiler,
                    "slots": caption_slots,
                },
                caption_slots,
            )
    if message.text:
        parsed = _to_html_template(message.text, message.entities)
        if parsed is None:
            return None
        text_html, text_slots = parsed
        if not text_html:
            return None
        return (
            {
                "kind": "text",
                "file_id": "",
                "text": text_html,
                "raw": message.text,
                "spoiler": False,
                "slots": text_slots,
            },
            text_slots,
        )
    return None


def _template_matches(template: str, candidate: str) -> bool:
    if not template or not candidate:
        return False
    if "{}" not in template:
        return template == candidate
    pattern = "^" + re.escape(template).replace(r"\{\}", r"(.+?)") + "$"
    return re.match(pattern, candidate, re.DOTALL) is not None


def _reply_media_info(reply) -> tuple[str, str] | None:
    if reply.sticker:
        return "sticker", reply.sticker.file_id
    if reply.video_note:
        return "video_note", reply.video_note.file_id
    if reply.voice:
        return "voice", reply.voice.file_id
    if reply.audio:
        return "audio", reply.audio.file_id
    if reply.document:
        return "document", reply.document.file_id
    if reply.animation:
        return "animation", reply.animation.file_id
    if reply.video:
        return "video", reply.video.file_id
    if reply.photo:
        return "photo", reply.photo[-1].file_id
    return None


def _match_reply_to_msg_key(reply) -> str | None:
    tracked = get_tracked_msg_key(reply.chat.id, reply.message_id)
    if tracked in BOT_MSG_KEYS:
        return tracked
    media_info = _reply_media_info(reply)
    reply_text = reply.text or reply.caption or ""
    if media_info:
        r_kind, r_fid = media_info
        for key, entry in iter_bot_msg_cache():
            if entry.get("kind") == r_kind and entry.get("file_id") == r_fid:
                return key
        return None
    if not reply_text:
        return None
    for key, entry in iter_bot_msg_cache():
        if entry.get("kind") == "text":
            raw_tpl = entry.get("raw") or entry.get("text") or ""
            if _template_matches(raw_tpl, reply_text):
                return key
    for key, (default_text, slots) in BOT_MSG_KEYS.items():
        if slots == 0 and default_text == reply_text:
            return key
    for key, (default_text, slots) in BOT_MSG_KEYS.items():
        if slots > 0 and _template_matches(default_text, reply_text):
            return key
    return None


def _extract_admin_media_target(target) -> tuple[str, str, str, bool] | None:
    if target.sticker:
        return "sticker", target.sticker.file_id, ADMIN_MEDIA_TYPE_STICKER, False
    if target.animation:
        return (
            "animation",
            target.animation.file_id,
            MEDIA_ANIMATION,
            bool(getattr(target, "has_media_spoiler", False)),
        )
    if target.video_note:
        return "video_note", target.video_note.file_id, MEDIA_NOTE, False
    if target.voice:
        return "voice", target.voice.file_id, MEDIA_AUDIO, False
    if target.video:
        return (
            "video",
            target.video.file_id,
            MEDIA_VIDEO,
            bool(getattr(target, "has_media_spoiler", False)),
        )
    if target.photo:
        return (
            "photo",
            target.photo[-1].file_id,
            ADMIN_MEDIA_TYPE_PHOTO,
            bool(getattr(target, "has_media_spoiler", False)),
        )
    if custom_emoji_html := _extract_only_custom_emojis_html(target):
        return "custom_emoji", custom_emoji_html, ADMIN_MEDIA_TYPE_EMOJI, False
    return None


async def _commit_admin_media(
    message,
    state_key: tuple[int, int],
    admin_media,
    extracted: tuple[str, str, str, bool],
) -> None:
    kind, file_id, label_type, spoiler = extracted
    await admin_media.set(kind, file_id, spoiler)
    set_admin_media_cache(kind, file_id, spoiler)
    ADMIN_MEDIA_STATE.pop(state_key, None)
    await send_bot_msg(message, "admin_media_saved", args=(label_type,))


async def handle_admin_media_assign(
    message, text: str | None, admin_media, owner_id: int
) -> bool:
    if not message.from_user or message.from_user.id != owner_id:
        return False
    state_key = (message.chat.id, message.from_user.id)
    if text == ADMIN_MEDIA_KEYWORD:
        reply = message.reply_to_message
        if reply:
            extracted = _extract_admin_media_target(reply)
            if not extracted:
                return False
            reset_label_state(state_key)
            MSG_STATE.pop(state_key, None)
            await _commit_admin_media(message, state_key, admin_media, extracted)
            return True
        reset_label_state(state_key)
        MSG_STATE.pop(state_key, None)
        ADMIN_MEDIA_STATE[state_key] = 0
        await send_bot_msg(message, "admin_media_prompt")
        return True
    if state_key not in ADMIN_MEDIA_STATE:
        return False
    extracted = _extract_admin_media_target(message)
    if not extracted:
        attempts = ADMIN_MEDIA_STATE[state_key] + 1
        if attempts >= 2:
            ADMIN_MEDIA_STATE.pop(state_key, None)
        else:
            ADMIN_MEDIA_STATE[state_key] = attempts
        await send_bot_msg(message, "admin_media_invalid")
        return True
    await _commit_admin_media(message, state_key, admin_media, extracted)
    return True


async def handle_bot_msg_change(
    message, bot, text: str | None, bot_msgs, owner_id: int
) -> bool:
    if not message.from_user or message.from_user.id != owner_id:
        return False
    state_key = (message.chat.id, message.from_user.id)
    if text == LABEL_CHANGE_KEYWORD:
        reply = message.reply_to_message
        if reply and reply.from_user and reply.from_user.id == bot.id:
            target_key = _match_reply_to_msg_key(reply)
            if not target_key:
                return False
            reset_label_state(state_key)
            ADMIN_MEDIA_STATE.pop(state_key, None)
            MSG_STATE[state_key] = {"key": target_key, "attempts": 0}
            await send_bot_msg(message, "msg_change_prompt")
            return True
        MSG_STATE.pop(state_key, None)
        return False
    state = MSG_STATE.get(state_key)
    if not state:
        return False
    target_key = state["key"]
    expected_slots = BOT_MSG_KEYS[target_key][1]
    extracted = _extract_bot_msg_payload(message)
    valid = False
    if extracted is not None:
        payload, new_slots = extracted
        if target_key == "msg_change_invalid":
            valid = True
        elif new_slots == expected_slots or new_slots == 0:
            valid = True
    if not valid:
        attempts = state["attempts"] + 1
        if attempts >= 2:
            MSG_STATE.pop(state_key, None)
        else:
            state["attempts"] = attempts
        await send_bot_msg(message, "msg_change_invalid")
        return True
    await bot_msgs.set(target_key, payload)
    set_bot_msg_cache(target_key, payload)
    MSG_STATE.pop(state_key, None)
    await send_bot_msg(message, "msg_change_saved")
    return True


async def handle_label_change(
    message, bot, text, labels, owner_id, send_fn, on_start=None
) -> bool:
    if not message.from_user or message.from_user.id != owner_id:
        return False
    state_key = (message.chat.id, message.from_user.id)
    if text == LABEL_CHANGE_KEYWORD:
        if on_start is not None:
            on_start(state_key)
        LABEL_STATE[state_key] = {"step": "key"}
        await send_fn(message, "label_prompt_key")
        return True
    state = LABEL_STATE.get(state_key)
    if not state:
        return False
    if state["step"] == "key":
        extracted = _extract_custom_emoji(message)
        key = _find_key(extracted[0], extracted[1]) if extracted else None
        if key is None:
            LABEL_STATE.pop(state_key, None)
            await send_fn(message, "label_not_found")
            return True
        state["key"] = key
        state["step"] = "value"
        await send_fn(message, "label_prompt_value")
        return True
    if state["step"] == "value":
        extracted = _extract_custom_emoji(message)
        if not extracted:
            LABEL_STATE.pop(state_key, None)
            await send_fn(message, "admin_media_invalid")
            return True
        clean_text, emoji, fallback = extracted
        old_text, old_emoji, old_fallback = get_label_entry(state["key"])
        old_display = _format_label_html(old_text, old_emoji, old_fallback)
        new_display = _format_label_html(clean_text, emoji, fallback)
        await labels.set(state["key"], clean_text, emoji, fallback)
        set_label_cache(state["key"], clean_text, emoji, fallback)
        await send_fn(
            message,
            "label_saved",
            args=(old_display, new_display),
            escape_args=False,
            html_default=True,
        )
        LABEL_STATE.pop(state_key, None)
        return True
    return False


async def apply_labels_dict(data: dict, labels) -> None:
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
            set_label_cache(key, norm_text, emoji, fallback)
        elif key in data and data[key] is None:
            await labels.set(key, default_val, None, None)
            set_label_cache(key, default_val, None, None)


async def apply_bot_msgs_dict(data: dict, bot_msgs) -> None:
    raw_msgs = data.get("bot_msgs")
    if not isinstance(raw_msgs, dict):
        return
    for key in BOT_MSG_KEYS:
        entry = raw_msgs.get(key)
        if isinstance(entry, dict) and entry.get("kind") in VALID_BOT_MSG_KINDS:
            clean = {
                "kind": entry["kind"],
                "file_id": entry.get("file_id", "")
                if isinstance(entry.get("file_id"), str)
                else "",
                "text": entry.get("text", "")
                if isinstance(entry.get("text"), str)
                else "",
                "raw": entry.get("raw", "")
                if isinstance(entry.get("raw"), str)
                else "",
                "spoiler": bool(entry.get("spoiler", False)),
                "slots": int(entry.get("slots", 0))
                if isinstance(entry.get("slots"), int)
                else 0,
            }
            if clean["kind"] == "text" and not clean["text"]:
                continue
            if clean["kind"] != "text" and not clean["file_id"]:
                continue
            await bot_msgs.set(key, clean)
            set_bot_msg_cache(key, clean)
        elif key in raw_msgs and raw_msgs[key] is None:
            await bot_msgs.delete(key)
            pop_bot_msg_cache(key)


def export_backup_bytes() -> bytes:
    payload = export_labels_payload()
    kind, file_id, spoiler = get_admin_media()
    if kind in VALID_ADMIN_MEDIA_KINDS and file_id:
        payload["admin_media"] = {
            "kind": kind,
            "file_id": file_id,
            "spoiler": bool(spoiler),
        }
    bot_msgs_payload = export_bot_msgs_payload()
    if bot_msgs_payload:
        payload["bot_msgs"] = bot_msgs_payload
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


async def apply_backup_bytes(
    raw: bytes, labels, admin_media=None, bot_msgs=None
) -> bool:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, TypeError):
        return False
    if not isinstance(data, dict):
        return False
    await apply_labels_dict(data, labels)
    media_entry = data.get("admin_media")
    if isinstance(media_entry, dict) and admin_media is not None:
        kind = media_entry.get("kind")
        file_id = media_entry.get("file_id")
        spoiler = bool(media_entry.get("spoiler", False))
        if (
            kind in VALID_ADMIN_MEDIA_KINDS
            and isinstance(file_id, str)
            and file_id
        ):
            await admin_media.set(kind, file_id, spoiler)
            set_admin_media_cache(kind, file_id, spoiler)
    if bot_msgs is not None:
        await apply_bot_msgs_dict(data, bot_msgs)
    return True
