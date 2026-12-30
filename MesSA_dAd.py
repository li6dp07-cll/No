import html

from Reply import (
    ADMIN_MEDIA_INVALID,
    ADMIN_MEDIA_PROMPT,
    ADMIN_MEDIA_SAVED,
    BOOT_TEXT,
    CONVERT_WAIT_MSG,
    EDIT_FAIL_MSG,
    EDIT_SEPARATOR_MSG,
    FEATURE_MSG,
    INTRUDER_MSG,
    INTRUDER_RESULT,
    LABEL_NOT_FOUND,
    LABEL_PROMPT_KEY,
    LABEL_PROMPT_VALUE,
    LABEL_SAVED,
    LANG_MSG,
    LINK_FAIL_TEXT,
    MERGE_FAIL,
    MERGE_NO_VIDEO,
    MERGE_SAVED,
    NOTE_REPLY_WAIT_MSG,
    MODE_DENIED,
    MODE_MSG,
    MSG_CHANGE_INVALID,
    MSG_CHANGE_PROMPT,
    MSG_CHANGE_SAVED,
    NO_AUDIO_MSG,
    PARTIAL_FAIL_MSG,
    PROGRESS_TEXT,
    RANDOM_REPLIES,
    WAIT_TEXT,
)
from cAsH_Two import safe_delete
from cAsH_dAd import get_bot_msg_cache, record_sent_msg, set_bot_msg_cache

BOT_MSG_KEYS: dict[str, tuple[str, int]] = {
    "mode_msg": (MODE_MSG, 0),
    "mode_denied": (MODE_DENIED, 0),
    "lang_msg": (LANG_MSG, 0),
    "feature_msg": (FEATURE_MSG, 1),
    "no_audio_msg": (NO_AUDIO_MSG, 1),
    "convert_wait_msg": (CONVERT_WAIT_MSG, 2),
    "edit_separator_msg": (EDIT_SEPARATOR_MSG, 0),
    "edit_fail_msg": (EDIT_FAIL_MSG, 1),
    "progress_text": (PROGRESS_TEXT, 0),
    "link_fail_text": (LINK_FAIL_TEXT, 1),
    "partial_fail_msg": (PARTIAL_FAIL_MSG, 0),
    "wait_text": (WAIT_TEXT, 0),
    "boot_text": (BOOT_TEXT, 0),
    "intruder_msg": (INTRUDER_MSG, 1),
    "intruder_result": (INTRUDER_RESULT, 1),
    "random_reply_0": (RANDOM_REPLIES[0], 0),
    "random_reply_1": (RANDOM_REPLIES[1], 0),
    "random_reply_2": (RANDOM_REPLIES[2], 0),
    "random_reply_3": (RANDOM_REPLIES[3], 0),
    "random_reply_4": (RANDOM_REPLIES[4], 1),
    "merge_saved": (MERGE_SAVED, 1),
    "merge_fail": (MERGE_FAIL, 1),
    "merge_no_video": (MERGE_NO_VIDEO, 0),
    "note_reply_wait_msg": (NOTE_REPLY_WAIT_MSG, 0),
    "label_prompt_key": (LABEL_PROMPT_KEY, 0),
    "label_prompt_value": (LABEL_PROMPT_VALUE, 0),
    "label_not_found": (LABEL_NOT_FOUND, 0),
    "label_saved": (LABEL_SAVED, 2),
    "admin_media_prompt": (ADMIN_MEDIA_PROMPT, 0),
    "admin_media_invalid": (ADMIN_MEDIA_INVALID, 0),
    "admin_media_saved": (ADMIN_MEDIA_SAVED, 1),
    "msg_change_prompt": (MSG_CHANGE_PROMPT, 0),
    "msg_change_invalid": (MSG_CHANGE_INVALID, 0),
    "msg_change_saved": (MSG_CHANGE_SAVED, 0),
}


async def load_bot_msgs(bot_msgs) -> None:
    for key in BOT_MSG_KEYS:
        entry = await bot_msgs.get(key)
        if entry:
            set_bot_msg_cache(key, entry)


def msg_text(key: str, *args) -> str:
    entry = get_bot_msg_cache(key)
    if entry and entry.get("raw"):
        raw = entry["raw"]
        if args and "{}" in raw:
            return raw.format(*args)
        return raw
    default_text, slots = BOT_MSG_KEYS[key]
    if args and slots > 0 and "{}" in default_text:
        return default_text.format(*args)
    return default_text


def render_bot_msg(
    key: str, *args, escape_args: bool = True, html_default: bool = False
) -> tuple[dict | None, str, str | None]:
    entry = get_bot_msg_cache(key)
    if entry:
        tpl = entry.get("text", "")
        if args and "{}" in tpl:
            safe_args = [
                html.escape(str(arg), quote=False) if escape_args else str(arg)
                for arg in args
            ]
            rendered = tpl.format(*safe_args)
        else:
            rendered = tpl
        return entry, rendered, "HTML" if rendered else None
    default_text, slots = BOT_MSG_KEYS[key]
    if args and slots > 0 and "{}" in default_text:
        rendered = default_text.format(*args)
    else:
        rendered = default_text
    return None, rendered, "HTML" if html_default else None


def _dispatch_media_call(
    sender_map: dict,
    entry: dict,
    caption: str,
    parse_mode: str | None,
    kwargs: dict,
):
    kind = entry["kind"]
    file_id = entry["file_id"]
    if kind in ("sticker", "video_note"):
        return sender_map[kind](file_id, **kwargs)
    caption_val = caption or None
    pm_val = parse_mode if caption_val else None
    if kind in ("voice", "audio", "document"):
        return sender_map[kind](
            file_id, caption=caption_val, parse_mode=pm_val, **kwargs
        )
    spoiler = bool(entry.get("spoiler", False))
    fn = sender_map.get(kind, sender_map["photo"])
    return fn(
        file_id,
        caption=caption_val,
        parse_mode=pm_val,
        has_spoiler=spoiler,
        **kwargs,
    )


def _send_media_entry(
    target, entry: dict, caption: str, parse_mode: str | None, use_answer: bool, kwargs: dict
):
    prefix = "answer" if use_answer else "reply"
    sender_map = {
        k: getattr(target, f"{prefix}_{k}")
        for k in (
            "sticker",
            "video_note",
            "voice",
            "audio",
            "document",
            "animation",
            "video",
            "photo",
        )
    }
    return _dispatch_media_call(sender_map, entry, caption, parse_mode, kwargs)


async def send_bot_msg(
    message,
    key: str,
    *,
    args: tuple = (),
    use_answer: bool = False,
    escape_args: bool = True,
    html_default: bool = False,
    **kwargs,
):
    entry, rendered, parse_mode = render_bot_msg(
        key, *args, escape_args=escape_args, html_default=html_default
    )
    if entry and entry.get("kind") != "text":
        sent = await _send_media_entry(
            message, entry, rendered, parse_mode, use_answer, kwargs
        )
    else:
        sender = message.answer if use_answer else message.reply
        if parse_mode:
            sent = await sender(rendered, parse_mode=parse_mode, **kwargs)
        else:
            sent = await sender(rendered, **kwargs)
    if sent:
        record_sent_msg(sent.chat.id, sent.message_id, key)
    return sent




