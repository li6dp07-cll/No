import logging

from aiogram.types import CallbackQuery

from Reply import (
    FEATURE_MSG,
    INTRUDER_ALLOW,
    INTRUDER_ALLOWED,
    INTRUDER_DENY,
    INTRUDER_DENIED,
    LANG_MSG,
    MODE_ANIMATION,
    MODE_DENIED,
    MODE_MSG,
    MODE_NOTE,
)
from bToN import (
    build_default_markup,
    build_lang_markup,
    build_merge_shortest_markup,
    build_mode_markup,
)
from bToN_Two import (
    build_animation_dimensions_markup,
    build_animation_markup,
    build_note_dimensions_markup,
    build_note_markup,
)
from cAsh import PENDING_MESSAGES

log = logging.getLogger("voicebot")

_FEATURE_BUILDERS = {
    "animation": (
        build_animation_markup,
        build_animation_dimensions_markup,
        MODE_ANIMATION,
    ),
    "note": (build_note_markup, build_note_dimensions_markup, MODE_NOTE),
}


def parse_callback(data: str) -> tuple[str, str | None, int, str] | None:
    if not data or "|" not in data:
        return None
    head, owner_part, mode_key = data.split("|", 2)
    if ":" in head:
        action, field = head.split(":", 1)
    else:
        action, field = head, None
    return action, field, int(owner_part), mode_key


async def mode_markup(modes, lang, restrict, clean, owner_id, mode_key, is_private):
    return build_mode_markup(
        await modes.get(mode_key),
        await lang.get(mode_key),
        owner_id,
        mode_key,
        is_private,
        (not is_private) and await restrict.is_restricted(mode_key),
        await clean.is_clean(mode_key),
    )


async def _handle_merge_shortest(callback, data: str, merge) -> bool:
    parts = data.split(":")
    if len(parts) != 2:
        await callback.answer()
        return True
    try:
        owner_id = int(parts[1])
    except ValueError:
        await callback.answer()
        return True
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


async def _handle_intruder(
    callback, data: str, allowed, admin_ids, pending_message_fn
) -> bool:
    parts = data.split(":")
    if len(parts) != 3:
        await callback.answer()
        return True
    sub, target_raw = parts[1], parts[2]
    try:
        target_id = int(target_raw)
    except ValueError:
        await callback.answer()
        return True
    user_id = callback.from_user.id
    if user_id not in admin_ids:
        await callback.answer(MODE_DENIED, show_alert=True)
        return True
    if sub == "allow":
        await allowed.allow(target_id)
        await callback.message.edit_text(INTRUDER_ALLOWED.format(INTRUDER_ALLOW))
        pending_message = PENDING_MESSAGES.pop(target_id, None)
        await callback.answer()
        if pending_message:
            await pending_message_fn(pending_message)
    else:
        await callback.message.edit_text(INTRUDER_DENIED.format(INTRUDER_DENY))
        await callback.answer()
    return True


async def _toggle_mode(modes, field: str, mode_key: str) -> str:
    current_mode = await modes.get(mode_key)
    if current_mode == field:
        previous = await modes.get_previous(mode_key)
        new_mode = previous if previous and previous != field else "default"
        if new_mode == field:
            new_mode = "voice"
        await modes.set_previous(mode_key, field)
    else:
        await modes.set_previous(mode_key, current_mode)
        new_mode = field
    await modes.set(mode_key, new_mode)
    return new_mode


async def _handle_toggle_state(
    callback, field, owner_id, mode_key, modes, lang, lang_code, animation, note, default
):
    if field == "lang":
        new_lang = not await lang.get(mode_key)
        await lang.set(mode_key, new_lang)
        current_code = await lang_code.get(mode_key)
        await callback.message.edit_reply_markup(
            reply_markup=build_lang_markup(new_lang, current_code, owner_id, mode_key)
        )
        return
    if field in ("animation", "note", "default"):
        await _toggle_mode(modes, field, mode_key)
        if field == "animation":
            settings = await animation.get(mode_key)
            await callback.message.edit_reply_markup(
                reply_markup=build_animation_markup(
                    settings,
                    owner_id,
                    mode_key,
                    await modes.get(mode_key) == "animation",
                )
            )
        elif field == "note":
            settings = await note.get(mode_key)
            await callback.message.edit_reply_markup(
                reply_markup=build_note_markup(
                    settings,
                    owner_id,
                    mode_key,
                    await modes.get(mode_key) == "note",
                )
            )
        else:
            settings = await default.get(mode_key)
            await callback.message.edit_reply_markup(
                reply_markup=build_default_markup(
                    settings, owner_id, mode_key, await modes.get(mode_key) == "default"
                )
            )


async def _handle_feature_menu(
    callback, action, field, owner_id, mode_key, modes, animation, note
):
    prefix = "animation" if action.startswith("animation") else "note"
    store = animation if prefix == "animation" else note
    menu_builder, _, title = _FEATURE_BUILDERS[prefix]
    if action.endswith("_menu"):
        settings = await store.get(mode_key)
        active = await modes.get(mode_key) == prefix
        await callback.message.edit_text(
            FEATURE_MSG.format(title),
            reply_markup=menu_builder(settings, owner_id, mode_key, active),
        )
        return
    settings = await store.get(mode_key)
    if field == "landscape":
        settings["landscape"] = not settings["landscape"]
        if settings["landscape"]:
            settings["portrait"] = False
    elif field == "portrait":
        settings["portrait"] = not settings["portrait"]
        if settings["portrait"]:
            settings["landscape"] = False
    elif field == "double_rotate":
        settings["double_rotate"] = not settings.get("double_rotate", False)
    elif field == "flip":
        settings["flip_left"] = not settings["flip_left"]
    await store.set(mode_key, settings)
    active = await modes.get(mode_key) == prefix
    await callback.message.edit_reply_markup(
        reply_markup=menu_builder(settings, owner_id, mode_key, active)
    )


async def _toggle_crop_pos(store, mode_key: str, field: str) -> dict:
    settings = await store.get(mode_key)
    current = settings.get("crop_pos", "center")
    settings["crop_pos"] = "center" if current == field else field
    await store.set(mode_key, settings)
    return settings


async def _handle_crop_pos(
    callback, field, owner_id, mode_key, modes, note
):
    settings = await _toggle_crop_pos(note, mode_key, field)
    active = await modes.get(mode_key) == "note"
    await callback.message.edit_reply_markup(
        reply_markup=build_note_markup(settings, owner_id, mode_key, active)
    )


async def _toggle_note_flag(callback, owner_id, mode_key, modes, note, key: str):
    settings = await note.get(mode_key)
    settings[key] = not settings.get(key, False)
    await note.set(mode_key, settings)
    active = await modes.get(mode_key) == "note"
    await callback.message.edit_reply_markup(
        reply_markup=build_note_markup(settings, owner_id, mode_key, active)
    )


async def _handle_crop_alt(callback, owner_id, mode_key, modes, note):
    await _toggle_note_flag(callback, owner_id, mode_key, modes, note, "crop_alt")


async def _handle_note_mute(callback, owner_id, mode_key, modes, note):
    await _toggle_note_flag(callback, owner_id, mode_key, modes, note, "mute_audio")


async def _handle_animation_crop(
    callback, field, owner_id, mode_key, animation
):
    settings = await _toggle_crop_pos(animation, mode_key, field)
    await callback.message.edit_reply_markup(
        reply_markup=build_animation_dimensions_markup(settings, owner_id, mode_key)
    )


async def _handle_dimensions(
    callback, action, field, owner_id, mode_key, animation, note
):
    prefix = "animation" if action.startswith("animation") else "note"
    store = animation if prefix == "animation" else note
    _, dims_builder, _ = _FEATURE_BUILDERS[prefix]
    settings = await store.get(mode_key)
    if action.endswith("_dim_ratio"):
        ratio = field.replace("_", ":")
        settings["crop_ratio"] = (
            "none" if settings.get("crop_ratio") == ratio else ratio
        )
        await store.set(mode_key, settings)
    await callback.message.edit_reply_markup(
        reply_markup=dims_builder(settings, owner_id, mode_key)
    )


async def _handle_restrict_toggle(
    callback, owner_id, mode_key, modes, lang, restrict, clean
):
    current = await restrict.is_restricted(mode_key)
    await restrict.set_restricted(mode_key, not current)
    await callback.message.edit_reply_markup(
        reply_markup=await mode_markup(
            modes, lang, restrict, clean, owner_id, mode_key, False
        )
    )


async def _handle_clean_toggle(
    callback, owner_id, mode_key, modes, lang, restrict, clean, is_private
):
    current = await clean.is_clean(mode_key)
    await clean.set_clean(mode_key, not current)
    await callback.message.edit_reply_markup(
        reply_markup=await mode_markup(
            modes, lang, restrict, clean, owner_id, mode_key, is_private
        )
    )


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
    elif action == "back":
        back_markup = await mode_markup(
            modes, lang, restrict, clean, owner_id, mode_key, is_private
        )
        if field == "default":
            await callback.message.edit_reply_markup(reply_markup=back_markup)
            await callback.answer()
            return
        await callback.message.edit_text(MODE_MSG, reply_markup=back_markup)
    elif action == "toggle":
        await _toggle_mode(modes, field, mode_key)
        markup = await mode_markup(
            modes, lang, restrict, clean, owner_id, mode_key, is_private
        )
        await callback.message.edit_reply_markup(reply_markup=markup)
    elif action in ("default_menu", "default_set"):
        settings = await default.get(mode_key)
        if action == "default_set":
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
