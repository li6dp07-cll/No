from MesSA_dAd import edit_bot_msg, send_bot_msg
from Reply import MODE_ANIMATION, MODE_DEFAULT, MODE_NOTE
from bToN_Two import build_default_markup, build_lang_markup, build_mode_markup
from bToN_cV import (
    build_animation_dimensions_markup,
    build_animation_markup,
    build_note_dimensions_markup,
    build_note_markup,
)
from cAsH_dAd import get_admin_media

_FEATURE_BUILDERS = {
    "animation": (
        build_animation_markup,
        build_animation_dimensions_markup,
        MODE_ANIMATION,
    ),
    "note": (build_note_markup, build_note_dimensions_markup, MODE_NOTE),
}


async def _open_section(
    message,
    text,
    user_id,
    mode_key,
    modes,
    animation,
    note,
    default,
    lang,
    lang_code,
):
    current_mode = await modes.get(mode_key)
    if text == MODE_ANIMATION:
        markup = build_animation_markup(
            await animation.get(mode_key),
            user_id,
            mode_key,
            current_mode == "animation",
        )
    elif text == MODE_NOTE:
        markup = build_note_markup(
            await note.get(mode_key), user_id, mode_key, current_mode == "note"
        )
    elif text == MODE_DEFAULT:
        markup = build_default_markup(
            await default.get(mode_key), user_id, mode_key, current_mode == "default"
        )
    else:
        markup = build_lang_markup(
            await lang.get(mode_key),
            await lang_code.get(mode_key),
            user_id,
            mode_key,
        )
    return await send_admin_menu(message, "mode_msg", markup)


def parse_callback(data: str) -> tuple[str, str | None, int, str] | None:
    if not data or "|" not in data:
        return None
    head, owner_part, mode_key = data.split("|", 2)
    if ":" in head:
        action, field = head.split(":", 1)
    else:
        action, field = head, None
    return action, field, int(owner_part), mode_key


async def mode_markup(
    modes,
    lang,
    restrict,
    clean,
    owner_id,
    mode_key,
    is_private,
    show_backup: bool = False,
):
    return build_mode_markup(
        await modes.get(mode_key),
        await lang.get(mode_key),
        owner_id,
        mode_key,
        is_private,
        (not is_private) and await restrict.is_restricted(mode_key),
        await clean.is_clean(mode_key),
        show_backup=show_backup,
    )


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
):
    if field == "lang":
        new_lang = not await lang.get(mode_key)
        await lang.set(mode_key, new_lang)
        current_code = await lang_code.get(mode_key)
        await callback.message.edit_reply_markup(
            reply_markup=build_lang_markup(new_lang, current_code, owner_id, mode_key)
        )
        return
    state_builders = {
        "animation": (animation, build_animation_markup),
        "note": (note, build_note_markup),
        "default": (default, build_default_markup),
    }
    if field in state_builders:
        store, builder = state_builders[field]
        await _toggle_mode(modes, field, mode_key)
        settings = await store.get(mode_key)
        await callback.message.edit_reply_markup(
            reply_markup=builder(
                settings,
                owner_id,
                mode_key,
                await modes.get(mode_key) == field,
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
        await update_admin_menu(
            callback.message,
            "feature_msg",
            menu_builder(settings, owner_id, mode_key, active),
            args=(title,),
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


async def _handle_flag_toggle(
    callback,
    owner_id,
    mode_key,
    modes,
    lang,
    restrict,
    clean,
    is_private: bool,
    getter,
    setter,
):
    await setter(mode_key, not await getter(mode_key))
    await callback.message.edit_reply_markup(
        reply_markup=await mode_markup(
            modes, lang, restrict, clean, owner_id, mode_key, is_private
        )
    )


async def _handle_restrict_toggle(
    callback, owner_id, mode_key, modes, lang, restrict, clean
):
    await _handle_flag_toggle(
        callback,
        owner_id,
        mode_key,
        modes,
        lang,
        restrict,
        clean,
        False,
        restrict.is_restricted,
        restrict.set_restricted,
    )


async def _handle_clean_toggle(
    callback, owner_id, mode_key, modes, lang, restrict, clean, is_private
):
    await _handle_flag_toggle(
        callback,
        owner_id,
        mode_key,
        modes,
        lang,
        restrict,
        clean,
        is_private,
        clean.is_clean,
        clean.set_clean,
    )


async def send_admin_menu(message, msg_key: str, markup):
    kind, file_id, spoiler = get_admin_media()
    if kind == "custom_emoji" and file_id:
        return await message.reply(file_id, parse_mode="HTML", reply_markup=markup)
    senders = {
        "sticker": message.reply_sticker,
        "animation": message.reply_animation,
        "video_note": message.reply_video_note,
        "voice": message.reply_voice,
        "video": message.reply_video,
        "photo": message.reply_photo,
    }
    sender = senders.get(kind) if file_id else None
    if sender:
        if kind in ("animation", "video", "photo") and spoiler:
            return await sender(file_id, has_spoiler=True, reply_markup=markup)
        return await sender(file_id, reply_markup=markup)
    return await send_bot_msg(message, msg_key, reply_markup=markup)


async def update_admin_menu(message, msg_key: str, markup, args: tuple = ()) -> None:
    kind, file_id, _ = get_admin_media()
    if kind and file_id:
        await message.edit_reply_markup(reply_markup=markup)
        return
    if getattr(message, "text", None):
        await edit_bot_msg(message, msg_key, args=args, reply_markup=markup)
        return
    await message.edit_reply_markup(reply_markup=markup)


async def send_owner_mode_menu(
    message,
    modes,
    lang,
    restrict,
    clean,
    user_id: int,
    mode_key: str,
    is_private: bool,
    admin_ids: list[int],
):
    show_backup = is_private and bool(admin_ids) and user_id == admin_ids[0]
    markup = await mode_markup(
        modes,
        lang,
        restrict,
        clean,
        user_id,
        mode_key,
        is_private,
        show_backup,
    )
    return await send_admin_menu(message, "mode_msg", markup)
