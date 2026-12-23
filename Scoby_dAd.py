import json

from MesSA_dAd import BOT_MSG_KEYS, send_bot_msg
from Nookie_dAd import (
    _extract_bot_msg_payload,
    _extract_only_custom_emojis_html,
    _reply_media_info,
    _template_matches,
)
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
from Scoby import _commit_admin_media, _extract_admin_media_target
from bToN import _find_key
from bToN_dAd import (
    LABEL_KEYS,
    _extract_custom_emoji,
    _format_label_html,
    _normalize_label_text,
    get_label_entry,
    set_label_cache,
)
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








