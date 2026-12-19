import logging

from aiogram.types import BufferedInputFile, CallbackQuery

from Nookie_cV import (
    _FEATURE_BUILDERS,
    _handle_animation_crop,
    _handle_clean_toggle,
    _handle_crop_alt,
    _handle_crop_pos,
    _handle_dimensions,
    _handle_feature_menu,
    _handle_note_mute,
    _handle_restrict_toggle,
    _handle_toggle_state,
    _toggle_mode,
    mode_markup,
    parse_callback,
)
from Reply import (
    INTRUDER_ALLOW,
    INTRUDER_ALLOWED,
    INTRUDER_DENIED,
    INTRUDER_DENY,
    LABEL_BACKUP_NAME,
    LANG_MSG,
    MODE_DENIED,
    MODE_MSG,
)
from bToN import (
    build_default_markup,
    build_intruder_done_markup,
    build_lang_markup,
    build_merge_shortest_markup,
)
from bToN_cV import export_labels_bytes
from cAsh import PENDING_MESSAGES

log = logging.getLogger("voicebot")


def _parse_colon_int(data: str, expected_parts: int, index: int) -> tuple[list[str], int] | None:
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
        await callback.answer(MODE_DENIED, show_alert=True)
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


def _intruder_group_name(message) -> str | None:
    text = message.text or ""
    encoded = text.encode("utf-16-le")
    for entity in message.entities or ():
        if entity.type == "spoiler":
            start = entity.offset * 2
            end = (entity.offset + entity.length) * 2
            title = encoded[start:end].decode("utf-16-le").strip()
            if title:
                return title
    return None


async def _intruder_user_name(bot, target_id: int, link_id: int) -> str | None:
    pending_message = PENDING_MESSAGES.get(target_id)
    if pending_message and getattr(pending_message, "from_user", None):
        name = pending_message.from_user.full_name
        if name:
            return name
    try:
        chat = await bot.get_chat(link_id)
        name = getattr(chat, "full_name", None) or getattr(chat, "title", None)
        if name:
            return name
    except Exception:
        pass
    return None


async def _edit_intruder_done(message, text: str, markup) -> None:
    try:
        await message.edit_text(text, reply_markup=markup)
    except Exception:
        await message.edit_text(text)


async def _handle_intruder(
    callback, data: str, allowed, admin_ids, pending_message_fn
) -> bool:
    parts = data.split(":")
    if len(parts) not in (3, 4, 5):
        await callback.answer()
        return True
    try:
        target_id = int(parts[2])
        link_id = int(parts[3]) if len(parts) >= 4 else target_id
    except ValueError:
        await callback.answer()
        return True
    if len(parts) == 5:
        is_group_owner = parts[4] == "1"
    else:
        is_group_owner = len(parts) == 4 and link_id != target_id
    sub = parts[1]
    user_id = callback.from_user.id
    if user_id not in admin_ids:
        await callback.answer(MODE_DENIED, show_alert=True)
        return True
    if is_group_owner:
        button_text = _intruder_group_name(callback.message)
    else:
        button_text = await _intruder_user_name(callback.bot, target_id, link_id)
    done_markup = build_intruder_done_markup(link_id, button_text)
    if sub == "allow":
        await allowed.allow(target_id)
        await _edit_intruder_done(
            callback.message,
            INTRUDER_ALLOWED.format(INTRUDER_ALLOW),
            done_markup,
        )
        pending_message = PENDING_MESSAGES.pop(target_id, None)
        await callback.answer()
        if pending_message:
            await pending_message_fn(pending_message)
    else:
        await _edit_intruder_done(
            callback.message,
            INTRUDER_DENIED.format(INTRUDER_DENY),
            done_markup,
        )
        await callback.answer()
    return True


async def handle_callback(
    callback: CallbackQuery,
    modes,
    adt,
    lang,
    lang_code,
    animation,
    note,
    default,
    allowed,
    restrict,
    clean,
    admin_ids,
    counter,
    btn_cycle,
    file_cache,
    pending,
    merge,
    labels,
    handle_message_fn,
) -> None:
    if callback.message.chat.type == "channel":
        await callback.answer()
        return
    data = callback.data or ""
    if data.startswith("merge_shortest:"):
        await _handle_merge_shortest(callback, data, merge)
        return
    if data.startswith("intruder:"):

        async def _pending_fn(pending_message):
            await handle_message_fn(
                pending_message,
                callback.bot,
                counter,
                modes,
                adt,
                lang,
                lang_code,
                btn_cycle,
                animation,
                note,
                default,
                file_cache,
                allowed,
                pending,
                restrict,
                clean,
                merge,
                labels,
                admin_ids,
            )

        await _handle_intruder(callback, data, allowed, admin_ids, _pending_fn)
        return
    parsed = parse_callback(data)
    if not parsed:
        await callback.answer()
        return
    action, field, owner_id, mode_key = parsed
    user_id = callback.from_user.id
    is_private = callback.message.chat.type == "private"
    show_backup = bool(admin_ids) and user_id == admin_ids[0]
    if not is_private and user_id != owner_id:
        await callback.answer(MODE_DENIED, show_alert=True)
        return
    if action in ("lang", "setlang") and not is_private:
        await callback.answer()
        return
    if action == "restrict_toggle":
        await _handle_restrict_toggle(
            callback, owner_id, mode_key, modes, lang, restrict, clean
        )
    elif action == "clean_toggle":
        await _handle_clean_toggle(
            callback, owner_id, mode_key, modes, lang, restrict, clean, is_private
        )
    elif action == "toggle_state":
        await _handle_toggle_state(
            callback,
            field,
            owner_id,
            mode_key,
            modes,
            lang,
            lang_code,
            animation,
            note,
            default,
        )
    elif action == "label_backup":
        if is_private and show_backup:
            doc = BufferedInputFile(export_labels_bytes(), filename=LABEL_BACKUP_NAME)
            await callback.message.answer_document(doc)
        await callback.answer()
        return
    elif action == "back":
        back_markup = await mode_markup(
            modes, lang, restrict, clean, owner_id, mode_key, is_private, show_backup
        )
        if field == "default":
            await callback.message.edit_reply_markup(reply_markup=back_markup)
            await callback.answer()
            return
        await callback.message.edit_text(MODE_MSG, reply_markup=back_markup)
    elif action == "toggle":
        await _toggle_mode(modes, field, mode_key)
        markup = await mode_markup(
            modes, lang, restrict, clean, owner_id, mode_key, is_private, show_backup
        )
        await callback.message.edit_reply_markup(reply_markup=markup)
    elif action in ("default_menu", "default_toggle", "default_set"):
        settings = await default.get(mode_key)
        if action == "default_toggle":
            current = settings.get("send_as", "document")
            settings["send_as"] = "document" if current == "video" else "video"
            await default.set(mode_key, settings)
        elif action == "default_set":
            settings["send_as"] = "video" if field == "video" else "document"
            await default.set(mode_key, settings)
        await callback.message.edit_reply_markup(
            reply_markup=build_default_markup(
                settings, owner_id, mode_key, await modes.get(mode_key) == "default"
            )
        )
    elif action == "lang":
        await callback.message.edit_text(
            LANG_MSG,
            reply_markup=build_lang_markup(
                await lang.get(mode_key),
                await lang_code.get(mode_key),
                owner_id,
                mode_key,
            ),
        )
    elif action == "setlang":
        await lang_code.set(mode_key, field)
        await callback.message.edit_reply_markup(
            reply_markup=build_lang_markup(
                await lang.get(mode_key), field, owner_id, mode_key
            )
        )
    elif action in ("animation_menu", "animation_set", "note_menu", "note_set"):
        await _handle_feature_menu(
            callback, action, field, owner_id, mode_key, modes, animation, note
        )
    elif action == "note_crop":
        await _handle_crop_pos(
            callback, field, owner_id, mode_key, modes, note
        )
    elif action == "note_alt":
        await _handle_crop_alt(callback, owner_id, mode_key, modes, note)
    elif action == "note_mute":
        await _handle_note_mute(callback, owner_id, mode_key, modes, note)
    elif action == "animation_crop":
        await _handle_animation_crop(
            callback, field, owner_id, mode_key, animation
        )
    elif action in (
        "animation_dimensions_menu",
        "note_dimensions_menu",
        "animation_dim_ratio",
        "note_dim_ratio",
    ):
        await _handle_dimensions(
            callback, action, field, owner_id, mode_key, animation, note
        )
    await callback.answer()
