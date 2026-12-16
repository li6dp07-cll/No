from Reply import MODE_ANIMATION
from bToN_Two import (
    build_animation_markup,
    build_layout_edit_markup,
    build_note_markup,
    default_layout,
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
            if len(row) == 1:
                row.pop(c_idx)
                if not row:
                    layout.pop(r_idx)
                layout.append([btn_id])
            else:
                if r_idx == 0:
                    row.pop(c_idx)
                    if not row:
                        layout.pop(r_idx)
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
            if len(row) == 1:
                row.pop(c_idx)
                if not row:
                    layout.pop(r_idx)
                layout.insert(0, [btn_id])
            else:
                if r_idx == len(layout) - 1:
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


def _detect_kind(callback):
    data = callback.data or ""
    head = data.split("|", 1)[0]
    parts = head.split(":")
    for part in parts:
        if part in ("animation", "note"):
            return part
    if data.startswith("animation") or "animation" in data:
        return "animation"
    text = callback.message.text or ""
    if MODE_ANIMATION in text:
        return "animation"
    return "note"


async def _layout_context(callback, mode_key, animation, note, btn_layout):
    prefix = _detect_kind(callback)
    store = animation if prefix == "animation" else note
    settings = await store.get(mode_key)
    layout = await btn_layout.get(prefix, mode_key) or default_layout(prefix)
    return prefix, store, settings, layout


async def handle_layout_open(
    callback, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit
):
    prefix, store, settings, layout = await _layout_context(
        callback, mode_key, animation, note, btn_layout
    )
    await btn_edit.set(
        prefix,
        mode_key,
        {
            "selected": None,
            "moved": False,
            "original": list(layout),
        },
    )
    active = await modes.get(mode_key) == prefix
    await callback.message.edit_reply_markup(
        reply_markup=build_layout_edit_markup(
            prefix, settings, owner_id, mode_key, active, layout, None, False
        )
    )


async def handle_layout_select(
    callback, field, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit
):
    prefix, store, settings, layout = await _layout_context(
        callback, mode_key, animation, note, btn_layout
    )
    state = await btn_edit.get(prefix, mode_key)
    btn_id = field.split(":")[-1] if field else None
    if state["selected"] == btn_id:
        state["selected"] = None
    else:
        state["selected"] = btn_id
    state["moved"] = False
    await btn_edit.set(prefix, mode_key, state)
    active = await modes.get(mode_key) == prefix
    await callback.message.edit_reply_markup(
        reply_markup=build_layout_edit_markup(
            prefix,
            settings,
            owner_id,
            mode_key,
            active,
            layout,
            state["selected"],
            state["moved"],
        )
    )


async def handle_layout_move(
    callback, field, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit
):
    prefix, store, settings, layout = await _layout_context(
        callback, mode_key, animation, note, btn_layout
    )
    state = await btn_edit.get(prefix, mode_key)
    if not state["selected"]:
        await callback.answer()
        return
    direction = field.split(":")[0] if field else None
    _move_button(layout, state["selected"], direction)
    await btn_layout.set(prefix, mode_key, layout)
    state["moved"] = True
    await btn_edit.set(prefix, mode_key, state)
    active = await modes.get(mode_key) == prefix
    await callback.message.edit_reply_markup(
        reply_markup=build_layout_edit_markup(
            prefix,
            settings,
            owner_id,
            mode_key,
            active,
            layout,
            state["selected"],
            state["moved"],
        )
    )


async def handle_layout_done(
    callback, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit
):
    prefix, store, settings, layout = await _layout_context(
        callback, mode_key, animation, note, btn_layout
    )
    await btn_edit.clear(prefix, mode_key)
    active = await modes.get(mode_key) == prefix
    builder = build_animation_markup if prefix == "animation" else build_note_markup
    await callback.message.edit_reply_markup(
        reply_markup=builder(settings, owner_id, mode_key, active, layout)
    )


async def handle_layout_cancel(
    callback, owner_id, mode_key, modes, animation, note, btn_layout, btn_edit
):
    prefix, store, settings, layout = await _layout_context(
        callback, mode_key, animation, note, btn_layout
    )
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
