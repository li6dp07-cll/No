import json
from MesSA_dAd import BOT_MSG_KEYS, msg_text, send_bot_msg
from Nookie_dAd import _extract_only_custom_emojis_html
from Reply import (
    ADMIN_MEDIA_TYPE_EMOJI,
    ADMIN_MEDIA_TYPE_PHOTO,
    ADMIN_MEDIA_TYPE_STICKER,
    MEDIA_ANIMATION,
    MEDIA_AUDIO,
    MEDIA_NOTE,
    MEDIA_VIDEO,
)
from bToN import export_labels_payload
from bToN_dAd import LABEL_KEYS, _normalize_label_text, set_label_cache
from cAsH import VALID_ADMIN_MEDIA_KINDS, VALID_BOT_MSG_KINDS
from cAsH_dAd import (
    ADMIN_MEDIA_STATE,
    export_bot_msgs_payload,
    get_admin_media,
    pop_bot_msg_cache,
    set_admin_media_cache,
    set_bot_msg_cache,
)
from bToN_Two import build_merge_shortest_markup


def _parse_colon_int(
    data: str, expected_parts: int, index: int
) -> tuple[list[str], int] | None:
    parts = data.split(":")
    if len(parts) != expected_parts:
        return None
    try:
        return parts, int(parts[index])
    except ValueError:
        return None


async def _handle_merge_shortest(callback, data: str, merge) -> bool:
    parsed = _parse_colon_int(data, 2, 1)
    if not parsed:
        await callback.answer()
        return True
    _, owner_id = parsed
    if callback.from_user.id != owner_id:
        await callback.answer(msg_text("mode_denied"), show_alert=True)
        return True
    new_state = await merge.toggle_shortest(owner_id)
    if new_state is None:
        await callback.answer()
        return True
    await callback.message.edit_reply_markup(
        reply_markup=build_merge_shortest_markup(owner_id, new_state)
    )
    await callback.answer()
    return True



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


async def _commit_admin_media(
    message,
    state_key: tuple[int, int],
    admin_media,
    extracted: tuple[str, str, str, bool],
) -> None:
    kind, file_id, label_type, spoiler = extracted
    await admin_media.set(kind, file_id, spoiler)
    set_admin_media_cache(kind, file_id, spoiler)
    await ADMIN_MEDIA_STATE.clear(state_key)
    await send_bot_msg(message, "admin_media_saved", args=(label_type,))

