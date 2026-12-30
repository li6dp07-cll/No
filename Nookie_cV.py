from aiogram import F
import random

from MesSA_Two import edit_bot_msg
from MesSA_dAd import send_bot_msg
from Reply import (
    LINK_FAIL_WORDS,
    MODE_ANIMATION,
    MODE_DEFAULT,
    MODE_NOTE,
    RANDOM_REPLIES,
)
from bToN import next_markup, send_with_safe_markup
from bToN_Two import build_default_markup, build_lang_markup, build_mode_markup
from bToN_cV import (
    build_animation_dimensions_markup,
    build_animation_markup,
    build_note_dimensions_markup,
    build_note_markup,
)
from Nookie import make_handler
from cAsH_dAd import get_admin_media

_FEATURE_BUILDERS = {
    "animation": (
        build_animation_markup,
        build_animation_dimensions_markup,
        MODE_ANIMATION,
    ),
    "note": (build_note_markup, build_note_dimensions_markup, MODE_NOTE),
}


async def send_random_reply(message, counter, btn_cycle, user_id: int, chat_id: int):
    index = await counter.next_index(user_id, len(RANDOM_REPLIES))
    return await send_with_safe_markup(
        send_bot_msg,
        message,
        f"random_reply_{index}",
        args=(random.choice(LINK_FAIL_WORDS),),
        reply_markup=await next_markup(btn_cycle, chat_id),
    )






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


def register(
    dispatcher,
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
):
    handler, callback = make_handler(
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
    dispatcher.message.register(
        handler,
        F.text
        | F.document
        | F.sticker
        | F.animation
        | F.video_note
        | F.voice
        | F.video
        | F.audio
        | F.photo,
    )
    dispatcher.callback_query.register(callback)

