import logging

from aiogram.types import CallbackQuery

from Reply import (
    ANIMATION_MSG,
    INTRUDER_ALLOWED,
    INTRUDER_DENIED,
    LANG_MSG,
    MODE_DENIED,
    MODE_MSG,
    NOTE_MSG,
)
from bToN import (
    build_default_markup,
    build_lang_markup,
    build_mode_markup,
)
from bToN_Two import (
    _feature_dimensions_markup,
    build_animation_dimensions_markup,
    build_animation_markup,
    build_feature_markup,
    build_layout_edit_markup,
    build_note_dimensions_markup,
    build_note_markup,
    default_layout,
)
from cAsh import PENDING_MESSAGES

log = logging.getLogger("voicebot")

_FEATURE_BUILDERS = {
    "animation": (build_animation_markup, build_animation_dimensions_markup, ANIMATION_MSG),
    "note": (build_note_markup, build_note_dimensions_markup, NOTE_MSG),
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
        await modes.get(mode_key), await lang.get(mode_key), owner_id, mode_key,
        is_private,
        (not is_private) and await restrict.is_restricted(mode_key),
        await clean.is_clean(mode_key),
    )


async def _handle_intruder(callback, data: str, allowed, admin_ids, pending_message_fn) -> bool:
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
        await callback.message.edit_text(INTRUDER_ALLOWED)
        pending_message = PENDING_MESSAGES.pop(target_id, None)
        await callback.answer()
        if pending_message:
            await pending_message_fn(pending_message)
    else:
        await callback.message.edit_text(INTRUDER_DENIED)
        await callback.answer()
    return True


async def _toggle_mode(modes, field: str, mode_key: str) -> str:
    current_mode = await modes.get(mode_key)
    if current_mode == field:
        previous = await modes.get_previous(mode_key)
        new_mode = previous if previous else "default"
    else:
        await modes.set_previous(mode_key, current_mode)
        new_mode = field
    await modes.set(mode_key, new_mode)
    return new_mode


async def _handle_toggle_state(callback, field, owner_id, mode_key, modes, lang, lang_code, animation, note, default):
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
            layout = await _get_layout(callback.bot, "animation", mode_key)
            await callback.message.edit_reply_markup(
                reply_markup=build_animation_markup(settings, owner_id, mode_key, await modes.get(mode_key) == "animation", layout)
            )
        elif field == "note":
            settings = await note.get(mode_key)
            layout = await _get_layout(callback.bot, "note", mode_key)
            await callback.message.edit_reply_markup(
                reply_markup=build_note_markup(settings, owner_id, mode_key, await modes.get(mode_key) == "note", layout)
            )
        else:
            settings = await default.get(mode_key)
            await callback.message.edit_reply_markup(
                reply_markup=build_default_markup(settings, owner_id, mode_key, await modes.get(mode_key) == "default")
            )


async def _get_layout(bot, kind, mode_key):
    return None


async def _handle_feature_menu(callback, action, field, owner_id, mode_key, modes, animation, note, btn_layout):
    prefix = "animation" if action.startswith("animation") else "note"
    store = animation if prefix == "animation" else note
    menu_builder, _, title = _FEATURE_BUILDERS[prefix]
    if action.endswith("_menu"):
        settings = await store.get(mode_key)
        active = await modes.get(mode_key) == prefix
        layout = await btn_layout.get(prefix, mode_key) or default_layout(prefix)
        await callback.message.edit_text(title, reply_markup=menu_builder(settings, owner_id, mode_key, active, layout))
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
    layout = await btn_layout.get(prefix, mode_key) or default_layout(prefix)
    await callback.message.edit_reply_markup(reply_markup=menu_builder(settings, owner_id, mode_key, active, layout))


async def _handle_crop_pos(callback, field, owner_id, mode_key, modes, note, btn_layout):
    settings = await note.get(mode_key)
    current = settings.get("crop_pos", "center")
    settings["crop_pos"] = "center" if current == field else field
    await note.set(mode_key, settings)
    active = await modes.get(mode_key) == "note"
    layout = await btn_layout.get("note", mode_key) or default_layout("note")
    await callback.message.edit_reply_markup(reply_markup=build_note_markup(settings, owner_id, mode_key, active, layout))


async def _handle_crop_alt(callback, owner_id, mode_key, modes, note, btn_layout):
    settings = await note.get(mode_key)
    settings["crop_alt"] = not settings.get("crop_alt", False)
    await note.set(mode_key, settings)
    active = await modes.get(mode_key) == "note"
    layout = await btn_layout.get("note", mode_key) or default_layout("note")
    await callback.message.edit_reply_markup(reply_markup=build_note_markup(settings, owner_id, mode_key, active, layout))


async def _handle_animation_crop(callback, field, owner_id, mode_key, animation, btn_layout):
    settings = await animation.get(mode_key)
    current = settings.get("crop_pos", "center")
    settings["crop_pos"] = "center" if current == field else field
    await animation.set(mode_key, settings)
    layout = await btn_layout.get("animation", mode_key) or default_layout("animation")
    await callback.message.edit_reply_markup(
        reply_markup=build_animation_dimensions_markup(settings, owner_id, mode_key)
    )


async def _handle_dimensions(callback, action, field, owner_id, mode_key, animation, note):
    prefix = "animation" if action.startswith("animation") else "note"
    store = animation if prefix == "animation" else note
    _, dims_builder, _ = _FEATURE_BUILDERS[prefix]
    settings = await store.get(mode_key)
    if action.endswith("_dim_ratio"):
        ratio = field.replace("_", ":")
        settings["crop_ratio"] = "none" if settings.get("crop_ratio") == ratio else ratio
        await store.set(mode_key, settings)
    await callback.message.edit_reply_markup(reply_markup=dims_builder(settings, owner_id, mode_key))


async def _handle_restrict_toggle(callback, owner_id, mode_key, modes, lang, restrict, clean):
    current = await restrict.is_restricted(mode_key)
    await restrict.set_restricted(mode_key, not current)
    await callback.message.edit_reply_markup(
        reply_markup=await mode_markup(modes, lang, restrict, clean, owner_id, mode_key, False)
    )


async def _handle_clean_toggle(callback, owner_id, mode_key, modes, lang, restrict, clean, is_private):
    current = await clean.is_clean(mode_key)
    await clean.set_clean(mode_key, not current)
    await callback.message.edit_reply_markup(
        reply_markup=await mode_markup(modes, lang, restrict, clean, owner_id, mode_key, is_private)
    )


async def _layout_context(callback, mode_key, animation, note, btn_layout):
    prefix = _detect_kind(callback)
    store = animation if prefix == "animation" else note
    settings = await store.get(mode_key)
    layout = await btn_layout.get(prefix, mode_key) or default_layout(prefix)
    return prefix, store, settings, layout


async def _handle_layout_open(callback, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit):
    prefix, store, settings, layout = await _layout_context(callback, mode_key, animation, note, btn_layout)
    await btn_edit.set(prefix, mode_key, {
        "selected": None,
        "moved": False,
        "original": list(layout),
    })
    active = await modes.get(mode_key) == prefix
    await callback.message.edit_reply_markup(
        reply_markup=build_layout_edit_markup(prefix, settings, owner_id, mode_key, active, layout, None, False)
    )


async def _handle_layout_select(callback, field, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit):
    prefix, store, settings, layout = await _layout_context(callback, mode_key, animation, note, btn_layout)
    state = await btn_edit.get(prefix, mode_key)
    if state["selected"] == field:
        state["selected"] = None
    else:
        state["selected"] = field
    state["moved"] = False
    await btn_edit.set(prefix, mode_key, state)
    active = await modes.get(mode_key) == prefix
    await callback.message.edit_reply_markup(
        reply_markup=build_layout_edit_markup(prefix, settings, owner_id, mode_key, active, layout, state["selected"], state["moved"])
    )


async def _handle_layout_move(callback, field, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit):
    prefix, store, settings, layout = await _layout_context(callback, mode_key, animation, note, btn_layout)
    state = await btn_edit.get(prefix, mode_key)
    if not state["selected"]:
        await callback.answer()
        return
    _move_button(layout, state["selected"], field)
    await btn_layout.set(prefix, mode_key, layout)
    state["moved"] = True
    await btn_edit.set(prefix, mode_key, state)
    active = await modes.get(mode_key) == prefix
    await callback.message.edit_reply_markup(
        reply_markup=build_layout_edit_markup(prefix, settings, owner_id, mode_key, active, layout, state["selected"], state["moved"])
    )


def _move_button(layout, btn_id, direction):
    for r_idx, row in enumerate(layout):
        if btn_id not in row:
            continue
        c_idx = row.index(btn_id)
        if direction == "right":
            if c_idx + 1 < len(row):
                row[c_idx], row[c_idx + 1] = row[c_idx + 1], row[c_idx]
            else:
                row[0], row[-1] = row[-1], row[0]
        elif direction == "left":
            if c_idx - 1 >= 0:
                row[c_idx], row[c_idx - 1] = row[c_idx - 1], row[c_idx]
            else:
                row[0], row[-1] = row[-1], row[0]
        elif direction == "up":
            if r_idx == 0:
                if c_idx == 0 and len(row) > 1:
                    row.pop(c_idx)
                    target = layout[-1]
                    mid = len(target) // 2
                    target.insert(mid, btn_id)
                    if not row:
                        layout.pop(0)
                elif c_idx == 0:
                    row.pop(c_idx)
                    if not row:
                        layout.pop(0)
                    layout.append([btn_id])
                else:
                    row.pop(c_idx)
                    if not row:
                        layout.pop(1)
                    layout.insert(0, [btn_id])
            else:
                target = layout[r_idx - 1]
                if c_idx == 0:
                    pos = 0
                elif c_idx == len(row) - 1:
                    pos = len(target)
                else:
                    pos = c_idx
                if pos <= len(target):
                    row.pop(c_idx)
                    target.insert(pos, btn_id)
                    if not row:
                        layout.pop(r_idx)
                else:
                    mid = len(target) // 2
                    row.pop(c_idx)
                    target.insert(mid, btn_id)
                    if not row:
                        layout.pop(r_idx)
        elif direction == "down":
            if r_idx == len(layout) - 1:
                if c_idx == len(row) - 1 and len(row) > 1:
                    row.pop(c_idx)
                    target = layout[0]
                    mid = len(target) // 2
                    target.insert(mid, btn_id)
                    if not row:
                        layout.pop(r_idx)
                elif c_idx == len(row) - 1:
                    row.pop(c_idx)
                    if not row:
                        layout.pop(r_idx)
                    layout.insert(0, [btn_id])
                else:
                    row.pop(c_idx)
                    if not row:
                        layout.pop(r_idx)
                    layout.append([btn_id])
            else:
                target = layout[r_idx + 1]
                if c_idx == 0:
                    pos = 0
                elif c_idx == len(row) - 1:
                    pos = len(target)
                else:
                    pos = c_idx
                if pos <= len(target):
                    row.pop(c_idx)
                    target.insert(pos, btn_id)
                    if not row:
                        layout.pop(r_idx)
                else:
                    mid = len(target) // 2
                    row.pop(c_idx)
                    target.insert(mid, btn_id)
                    if not row:
                        layout.pop(r_idx)
        return


async def _handle_layout_done(callback, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit):
    prefix, store, settings, layout = await _layout_context(callback, mode_key, animation, note, btn_layout)
    await btn_edit.clear(prefix, mode_key)
    active = await modes.get(mode_key) == prefix
    builder = build_animation_markup if prefix == "animation" else build_note_markup
    await callback.message.edit_reply_markup(
        reply_markup=builder(settings, owner_id, mode_key, active, layout)
    )


async def _handle_layout_cancel(callback, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit):
    prefix, store, settings, layout = await _layout_context(callback, mode_key, animation, note, btn_layout)
    state = await btn_edit.get(prefix, mode_key)
    original = state.get("original")
    if original:
        await btn_layout.set(prefix, mode_key, original)
        layout = original
    await btn_edit.clear(prefix, mode_key)
    active = await modes.get(mode_key) == prefix
    builder = build_animation_markup if prefix == "animation" else build_note_markup
    await callback.message.edit_reply_markup(
        reply_markup=builder(settings, owner_id, mode_key, active, layout)
    )


def _detect_kind(callback) -> str:
    if callback.data.startswith("animation") or "animation" in callback.data:
        return "animation"
    text = callback.message.text or ""
    if "ستيكر" in text:
        return "animation"
    return "note"


async def handle_callback(callback: CallbackQuery, modes, adt, lang, lang_code, animation, note, default, allowed, restrict, clean, admin_ids, counter, btn_cycle, file_cache, pending, btn_layout, btn_edit, handle_message_fn) -> None:
    if callback.message.chat.type == "channel":
        await callback.answer()
        return

    data = callback.data or ""
    if data.startswith("intruder:"):

        async def _pending_fn(pending_message):
            await handle_message_fn(
                pending_message, callback.bot, counter, modes, adt, lang, lang_code,
                btn_cycle, animation, note, default, file_cache, allowed, pending, restrict, clean, admin_ids,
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
        await _handle_restrict_toggle(callback, owner_id, mode_key, modes, lang, restrict, clean)

    elif action == "clean_toggle":
        await _handle_clean_toggle(callback, owner_id, mode_key, modes, lang, restrict, clean, is_private)

    elif action == "toggle_state":
        await _handle_toggle_state(callback, field, owner_id, mode_key, modes, lang, lang_code, animation, note, default)

    elif action == "back":
        mode_markup = await mode_markup(modes, lang, restrict, clean, owner_id, mode_key, is_private)
        if field == "default":
            await callback.message.edit_reply_markup(reply_markup=mode_markup)
            await callback.answer()
            return
        await callback.message.edit_text(MODE_MSG, reply_markup=mode_markup)

    elif action == "toggle":
        await _toggle_mode(modes, field, mode_key)
        markup = await mode_markup(modes, lang, restrict, clean, owner_id, mode_key, is_private)
        await callback.message.edit_reply_markup(reply_markup=markup)

    elif action in ("default_menu", "default_set"):
        settings = await default.get(mode_key)
        if action == "default_set":
            settings["send_as"] = "video" if field == "video" else "document"
            await default.set(mode_key, settings)
        await callback.message.edit_reply_markup(
            reply_markup=build_default_markup(settings, owner_id, mode_key, await modes.get(mode_key) == "default")
        )

    elif action == "lang":
        await callback.message.edit_text(
            LANG_MSG,
            reply_markup=build_lang_markup(await lang.get(mode_key), await lang_code.get(mode_key), owner_id, mode_key),
        )

    elif action == "setlang":
        await lang_code.set(mode_key, field)
        await callback.message.edit_reply_markup(
            reply_markup=build_lang_markup(await lang.get(mode_key), field, owner_id, mode_key)
        )

    elif action in ("animation_menu", "animation_set", "note_menu", "note_set"):
        await _handle_feature_menu(callback, action, field, owner_id, mode_key, modes, animation, note, btn_layout)

    elif action == "note_crop":
        await _handle_crop_pos(callback, field, owner_id, mode_key, modes, note, btn_layout)

    elif action == "note_alt":
        await _handle_crop_alt(callback, owner_id, mode_key, modes, note, btn_layout)

    elif action == "animation_crop":
        await _handle_animation_crop(callback, field, owner_id, mode_key, animation, btn_layout)

    elif action in ("animation_dimensions_menu", "note_dimensions_menu", "animation_dim_ratio", "note_dim_ratio"):
        await _handle_dimensions(callback, action, field, owner_id, mode_key, animation, note)

    elif action == "layout_open":
        await _handle_layout_open(callback, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit)

    elif action == "layout_select":
        await _handle_layout_select(callback, field, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit)

    elif action == "layout_move":
        await _handle_layout_move(callback, field, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit)

    elif action == "layout_done":
        await _handle_layout_done(callback, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit)

    elif action == "layout_cancel":
        await _handle_layout_cancel(callback, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit)

    await callback.answer()