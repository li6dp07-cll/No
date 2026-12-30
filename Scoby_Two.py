from aiogram.types import BufferedInputFile, CallbackQuery

from MesSA_dAd import msg_text
from Nookie import _handle_intruder
from Nookie_cV import mode_markup, parse_callback, update_admin_menu
from Scoby_cV import _handle_flag_toggle
from Reply import LABEL_BACKUP_NAME
from Scoby import _handle_merge_shortest
from Scoby_cV import (
    _handle_animation_crop,
    _handle_clean_toggle,
    _handle_crop_alt,
    _handle_crop_pos,
    _handle_dimensions,
    _handle_feature_menu,
    _handle_note_mute,
    _handle_toggle_state,
    _toggle_mode,
)
from Scoby import export_backup_bytes
from bToN_Two import build_default_markup, build_lang_markup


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
    note_reply,
    labels,
    admin_media,
    bot_msgs,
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
                note_reply,
                labels,
                admin_media,
                bot_msgs,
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
        await callback.answer(msg_text("mode_denied"), show_alert=True)
        return
    if action in ("lang", "setlang") and not is_private:
        await callback.answer()
        return
    if action == "restrict_toggle":
        await _handle_restrict_toggle(
            callback, owner_id, mode_key, modes, lang, restrict, clean, show_backup
        )
    elif action == "clean_toggle":
        await _handle_clean_toggle(
            callback,
            owner_id,
            mode_key,
            modes,
            lang,
            restrict,
            clean,
            is_private,
            show_backup,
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
            doc = BufferedInputFile(export_backup_bytes(), filename=LABEL_BACKUP_NAME)
            await callback.message.answer_document(doc)
        await callback.answer()
        return
    elif action == "back":
        back_markup = await mode_markup(
            modes, lang, restrict, clean, owner_id, mode_key, is_private, show_backup
        )
        await update_admin_menu(callback.message, "mode_msg", back_markup)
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
        await update_admin_menu(
            callback.message,
            "lang_msg",
            build_lang_markup(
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


async def _handle_restrict_toggle(
    callback, owner_id, mode_key, modes, lang, restrict, clean, show_backup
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
        show_backup,
        restrict.is_restricted,
        restrict.set_restricted,
    )

