import html
import random

from MesSA_Two import edit_bot_msg
from MesSA_cV import send_bot_msg_to_chat
from MesSA_dAd import render_bot_msg
from Reply import INTRUDER_ALLOW, INTRUDER_DENY, INTRUDER_PRIVATE_WORDS
from bToN import build_intruder_done_markup, build_intruder_markup
from cAsH_Two import PENDING_MESSAGES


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
        entry, body, _ = render_bot_msg("intruder_msg", word)
        if entry and entry.get("kind") != "text":
            await send_bot_msg_to_chat(
                bot,
                owner_id,
                "intruder_msg",
                args=(word,),
                reply_markup=build_intruder_markup(target_id),
            )
            return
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
    await send_bot_msg_to_chat(
        bot,
        owner_id,
        "intruder_msg",
        args=(f"<tg-spoiler>{title_html}</tg-spoiler>",),
        escape_args=False,
        html_default=True,
        reply_markup=build_intruder_markup(
            target_id,
            group_owner or target_id,
            is_group_owner=group_owner is not None,
        ),
        disable_web_page_preview=True,
    )


def _intruder_group_name(message) -> str | None:
    text = message.text or message.caption or ""
    encoded = text.encode("utf-16-le")
    entities = message.entities or message.caption_entities or ()
    for entity in entities:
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


async def _edit_intruder_done(message, action_word: str, markup) -> None:
    try:
        await edit_bot_msg(
            message,
            "intruder_result",
            args=(action_word,),
            reply_markup=markup,
        )
    except Exception:
        await edit_bot_msg(message, "intruder_result", args=(action_word,))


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
        await callback.answer(msg_text("mode_denied"), show_alert=True)
        return True
    if is_group_owner:
        button_text = _intruder_group_name(callback.message)
    else:
        button_text = await _intruder_user_name(callback.bot, target_id, link_id)
    done_markup = build_intruder_done_markup(link_id, button_text)
    if sub == "allow":
        await allowed.allow(target_id)
        await _edit_intruder_done(callback.message, INTRUDER_ALLOW, done_markup)
        pending_message = PENDING_MESSAGES.pop(target_id, None)
        await callback.answer()
        if pending_message:
            await pending_message_fn(pending_message)
    else:
        await _edit_intruder_done(callback.message, INTRUDER_DENY, done_markup)
        await callback.answer()
    return True


def make_handler(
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
    from Nookie_Two import handle_message
    from Scoby_Two import handle_callback
    async def on_message(message, bot):
        return await handle_message(
            message,
            bot,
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

    async def on_callback(callback):
        return await handle_callback(
            callback,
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
            handle_message,
        )

    return on_message, on_callback

