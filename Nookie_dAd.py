import html
import re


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


async def _record_adt_message(adt, mode_key: str, message_id: int) -> None:
    old_messages = await adt.get_messages(mode_key)
    old_messages.append(message_id)
    await adt.save_messages(mode_key, old_messages)


async def _reject_unmerged(message, merge, user_id: int) -> bool:
    if not await merge.has(user_id):
        return False
    count = await merge.bump_attempts(user_id)
    if count == 1:
        await send_bot_msg(message, "merge_no_video")
    else:
        await merge.clear(user_id)
    return True


async def _reject_note_reply(message, note_reply, user_id: int) -> bool:
    if not await note_reply.has(user_id):
        return False
    count = await note_reply.bump_attempts(user_id)
    if count == 1:
        await send_bot_msg(message, "note_reply_wait_msg")
    else:
        await note_reply.clear(user_id)
    return True

