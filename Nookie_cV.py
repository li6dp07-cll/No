import html
import random

from Reply import (
    FEATURE_MSG,
    INTRUDER_MSG,
    INTRUDER_PRIVATE_WORDS,
    LINK_FAIL_WORDS,
    MERGE_NO_VIDEO,
    MODE_ANIMATION,
    MODE_DEFAULT,
    MODE_MSG,
    MODE_NOTE,
    RANDOM_REPLIES,
)
from bToN import (
    build_default_markup,
    build_intruder_markup,
    build_lang_markup,
    build_mode_markup,
)
from bToN_Two import (
    build_animation_dimensions_markup,
    build_animation_markup,
    build_note_dimensions_markup,
    build_note_markup,
)

_FEATURE_BUILDERS = {
    "animation": (
        build_animation_markup,
        build_animation_dimensions_markup,
        MODE_ANIMATION,
    ),
    "note": (build_note_markup, build_note_dimensions_markup, MODE_NOTE),
}


async def _group_owner_id(bot, chat_id: int) -> int | None:
    try:
        admins = await bot.get_chat_administrators(chat_id)
    except Exception:
        return None
    for member in admins:
        if member.status == "creator":
            return member.user.id
    for member in admins:
        if member.status == "administrator":
            return member.user.id
    return None


async def notify_intruder(
    bot, message, target_id: int, admin_ids: list[int]
) -> None:
    if not admin_ids:
        return
    owner_id = admin_ids[0]
    if message.chat.type == "private":
        word = random.choice(INTRUDER_PRIVATE_WORDS)
        body = INTRUDER_MSG.format(word)
        text = f'<a href="tg://user?id={target_id}">{body}</a>'
        try:
            await bot.send_message(
                owner_id,
                text,
                reply_markup=build_intruder_markup(target_id),
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
            return
        except Exception:
            pass
    chat_title = html.escape(message.chat.title or str(message.chat.id))
    group_owner = await _group_owner_id(bot, message.chat.id)
    title_html = (
        f'<a href="tg://user?id={group_owner}">{chat_title}</a>'
        if group_owner
        else chat_title
    )
    text = INTRUDER_MSG.format(f"<tg-spoiler>{title_html}</tg-spoiler>")
    await bot.send_message(
        owner_id,
        text,
        reply_markup=build_intruder_markup(target_id),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


def format_intruder_result(
    callback_message, target_id: int, base_text: str
) -> str:
    escaped_base = html.escape(base_text)
    link_id = target_id
    for entity in callback_message.entities or ():
        if entity.type == "text_link" and entity.url:
            if entity.url.startswith("tg://user?id="):
                try:
                    link_id = int(entity.url.split("=", 1)[1])
                except ValueError:
                    pass
                break
    return f'<a href="tg://user?id={link_id}">{escaped_base}</a>'


def _pick_random_reply(index: int) -> str:
    reply_text = RANDOM_REPLIES[index]
    if "{}" in reply_text:
        reply_text = reply_text.format(random.choice(LINK_FAIL_WORDS))
    return reply_text


async def _record_adt_message(adt, mode_key: str, message_id: int) -> None:
    old_messages = await adt.get_messages(mode_key)
    old_messages.append(message_id)
    await adt.save_messages(mode_key, old_messages)


async def _reject_unmerged(message, merge, user_id: int) -> bool:
    if not await merge.has(user_id):
        return False
    count = await merge.bump_attempts(user_id)
    if count == 1:
        await message.reply(MERGE_NO_VIDEO)
    else:
        await merge.clear(user_id)
    return True


async def _open_section(
    message,
    bot,
    text,
    user_id,
    mode_key,
    modes,
    adt,
    animation,
    note,
    default,
    lang,
    lang_code,
    is_private,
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
    sent = await message.reply(MODE_MSG, reply_markup=markup)
    if not is_private:
        await _record_adt_message(adt, mode_key, sent.message_id)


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
