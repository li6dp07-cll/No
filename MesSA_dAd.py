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


def _send_media_entry(
    target, entry: dict, caption: str, parse_mode: str | None, use_answer: bool, kwargs: dict
):
    kind = entry["kind"]
    file_id = entry["file_id"]
    spoiler = bool(entry.get("spoiler", False))
    caption_val = caption or None
    pm_val = parse_mode if caption_val else None
    if kind == "sticker":
        fn = target.answer_sticker if use_answer else target.reply_sticker
        return fn(file_id, **kwargs)
    if kind == "video_note":
        fn = target.answer_video_note if use_answer else target.reply_video_note
        return fn(file_id, **kwargs)
    if kind == "voice":
        fn = target.answer_voice if use_answer else target.reply_voice
        return fn(file_id, caption=caption_val, parse_mode=pm_val, **kwargs)
    if kind == "audio":
        fn = target.answer_audio if use_answer else target.reply_audio
        return fn(file_id, caption=caption_val, parse_mode=pm_val, **kwargs)
    if kind == "document":
        fn = target.answer_document if use_answer else target.reply_document
        return fn(file_id, caption=caption_val, parse_mode=pm_val, **kwargs)
    if kind == "animation":
        fn = target.answer_animation if use_answer else target.reply_animation
        return fn(
            file_id, caption=caption_val, parse_mode=pm_val, has_spoiler=spoiler, **kwargs
        )
    if kind == "video":
        fn = target.answer_video if use_answer else target.reply_video
        return fn(
            file_id, caption=caption_val, parse_mode=pm_val, has_spoiler=spoiler, **kwargs
        )
    fn = target.answer_photo if use_answer else target.reply_photo
    return fn(
        file_id, caption=caption_val, parse_mode=pm_val, has_spoiler=spoiler, **kwargs
    )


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


async def send_bot_msg_to_chat(
    bot,
    chat_id: int,
    key: str,
    *,
    args: tuple = (),
    escape_args: bool = True,
    html_default: bool = False,
    **kwargs,
):
    entry, rendered, parse_mode = render_bot_msg(
        key, *args, escape_args=escape_args, html_default=html_default
    )
    if entry and entry.get("kind") != "text":
        kind = entry["kind"]
        file_id = entry["file_id"]
        spoiler = bool(entry.get("spoiler", False))
        caption_val = rendered or None
        pm_val = parse_mode if caption_val else None
        if kind == "sticker":
            sent = await bot.send_sticker(chat_id, file_id, **kwargs)
        elif kind == "video_note":
            sent = await bot.send_video_note(chat_id, file_id, **kwargs)
        elif kind == "voice":
            sent = await bot.send_voice(
                chat_id, file_id, caption=caption_val, parse_mode=pm_val, **kwargs
            )
        elif kind == "audio":
            sent = await bot.send_audio(
                chat_id, file_id, caption=caption_val, parse_mode=pm_val, **kwargs
            )
        elif kind == "document":
            sent = await bot.send_document(
                chat_id, file_id, caption=caption_val, parse_mode=pm_val, **kwargs
            )
        elif kind == "animation":
            sent = await bot.send_animation(
                chat_id, file_id, caption=caption_val, parse_mode=pm_val, has_spoiler=spoiler, **kwargs
            )
        elif kind == "video":
            sent = await bot.send_video(
                chat_id, file_id, caption=caption_val, parse_mode=pm_val, has_spoiler=spoiler, **kwargs
            )
        else:
            sent = await bot.send_photo(
                chat_id, file_id, caption=caption_val, parse_mode=pm_val, has_spoiler=spoiler, **kwargs
            )
    elif parse_mode:
        sent = await bot.send_message(
            chat_id, rendered, parse_mode=parse_mode, **kwargs
        )
    else:
        sent = await bot.send_message(chat_id, rendered, **kwargs)
    if sent:
        record_sent_msg(chat_id, sent.message_id, key)
    return sent


async def edit_bot_msg(
    target_message,
    key: str,
    *,
    args: tuple = (),
    escape_args: bool = True,
    html_default: bool = False,
    **kwargs,
):
    entry, rendered, parse_mode = render_bot_msg(
        key, *args, escape_args=escape_args, html_default=html_default
    )
    is_text_target = bool(getattr(target_message, "text", None))
    is_text_new = not entry or entry.get("kind") == "text"
    if is_text_target and is_text_new:
        if parse_mode:
            edited = await target_message.edit_text(
                rendered, parse_mode=parse_mode, **kwargs
            )
        else:
            edited = await target_message.edit_text(rendered, **kwargs)
        record_sent_msg(target_message.chat.id, target_message.message_id, key)
        return edited
    await safe_delete(target_message)
    return await send_bot_msg(
        target_message,
        key,
        args=args,
        use_answer=True,
        escape_args=escape_args,
        html_default=html_default,
        **kwargs,
    )
