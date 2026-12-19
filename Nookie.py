import html
import logging
import random
import re

from aiogram import F
from aiogram.types import Message

import Nookie_Two
from Reply import (
    ADMIN_COMMANDS,
    BOT_TRIGGER,
    EDIT_KEYWORDS,
    INTRUDER_MSG,
    INTRUDER_PRIVATE_WORDS,
    LINK_FAIL_WORDS,
    MERGE_APPLY,
    MERGE_KEYWORD,
    MERGE_NO_VIDEO,
    MODE_ANIMATION,
    MODE_DEFAULT,
    MODE_LANG,
    MODE_MSG,
    MODE_NOTE,
    MODE_VOICE,
    RANDOM_REPLIES,
)
from bToN import (
    build_default_markup,
    build_intruder_markup,
    build_lang_markup,
    build_mode_markup,
    next_markup,
)
from bToN_Two import build_animation_markup, build_note_markup
from bToN_cV import handle_label_change
from cAsh import PENDING_MESSAGES, get_mode_key, safe_delete
from ediT import set_edit_state
from ediT_Two import handle_pending_edit
from MesSA import check_is_admin, process_url
from MesSA_Two import (
    handle_admin_logic,
    handle_media_request,
    handle_translation_logic,
)
from sTick import handle_merge_keyword

log = logging.getLogger("voicebot")
URL_RE = re.compile(r"https?://\S+")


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


def _pick_random_reply(index: int) -> str:
    reply_text = RANDOM_REPLIES[index]
    if "{}" in reply_text:
        reply_text = reply_text.format(random.choice(LINK_FAIL_WORDS))
    return reply_text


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
        old_messages = await adt.get_messages(mode_key)
        old_messages.append(sent.message_id)
        await adt.save_messages(mode_key, old_messages)


async def handle_message(
    message: Message,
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
    labels,
    admin_ids,
) -> None:
    if message.chat.type == "channel":
        return
    is_private = message.chat.type == "private"
    target_id = (
        message.from_user.id if is_private and message.from_user else message.chat.id
    )
    permitted = target_id in admin_ids or await allowed.is_allowed(target_id)
    if not permitted:
        PENDING_MESSAGES[target_id] = message
        if not await pending.recently_notified(target_id):
            await pending.mark(target_id)
            await notify_intruder(bot, message, target_id, admin_ids)
        return
    if not message.text:
        return
    text = message.text.strip()
    chat_id, user_id, mode_key = get_mode_key(message)
    if text not in (MERGE_KEYWORD, MERGE_APPLY):
        if await merge.has(user_id):
            count = await merge.bump_attempts(user_id)
            if count == 1:
                await message.reply(MERGE_NO_VIDEO)
            else:
                await merge.clear(user_id)
            return
    elif text == MERGE_APPLY and (
        not message.reply_to_message or not message.reply_to_message.video_note
    ):
        if await merge.has(user_id):
            count = await merge.bump_attempts(user_id)
            if count == 1:
                await message.reply(MERGE_NO_VIDEO)
            else:
                await merge.clear(user_id)
            return
    if await handle_label_change(message, bot, text, labels, admin_ids[0]):
        return
    if await handle_pending_edit(message, bot, file_cache, btn_cycle):
        return
    if message.reply_to_message and text in (MODE_NOTE, MODE_VOICE, MODE_ANIMATION):
        if await handle_media_request(
            message, bot, text, animation, note, file_cache, btn_cycle
        ):
            return
    if message.reply_to_message and text in (MERGE_KEYWORD, MERGE_APPLY):
        if await handle_merge_keyword(
            message, bot, text, merge, note, file_cache, btn_cycle
        ):
            return
    if message.reply_to_message and text.startswith(EDIT_KEYWORDS):
        reply = message.reply_to_message
        if (
            reply.voice
            or reply.video_note
            or reply.video
            or reply.animation
            or reply.document
        ):
            await set_edit_state(message, bot)
            return
    if url_match := URL_RE.search(text):
        url = url_match.group(0)
        if "t.me/" in url or "telegram.me/" in url:
            if is_private:
                index = await counter.next_index(user_id, len(RANDOM_REPLIES))
                await message.reply(
                    _pick_random_reply(index),
                    reply_markup=await next_markup(btn_cycle, chat_id),
                )
            return
        use_answer = await clean.is_clean(mode_key)
        if use_answer:
            await safe_delete(message)
        if not is_private and await restrict.is_restricted(mode_key):
            if not await check_is_admin(bot, chat_id, user_id):
                return
        current_mode = await modes.get(mode_key)
        await process_url(
            message,
            bot,
            url,
            mode_key,
            current_mode,
            animation,
            note,
            default,
            file_cache,
            btn_cycle,
            use_answer,
        )
        return
    if text in ADMIN_COMMANDS:
        if await handle_admin_logic(message, bot, mode_key, adt):
            markup = await Nookie_Two.mode_markup(
                modes, lang, restrict, clean, user_id, mode_key, is_private
            )
            sent_message = await message.reply(MODE_MSG, reply_markup=markup)
            if not is_private:
                old_messages = await adt.get_messages(mode_key)
                old_messages.append(sent_message.message_id)
                await adt.save_messages(mode_key, old_messages)
            return
    if text in (MODE_ANIMATION, MODE_NOTE, MODE_DEFAULT) or (
        text == MODE_LANG and is_private
    ):
        if is_private or await check_is_admin(bot, chat_id, user_id):
            await _open_section(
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
            )
            return
    if is_private and await lang.get(mode_key):
        translated = await handle_translation_logic(text, mode_key, lang_code)
        if translated:
            await message.reply(translated)
            return
    if is_private or text == BOT_TRIGGER:
        index = await counter.next_index(user_id, len(RANDOM_REPLIES))
        await message.reply(
            _pick_random_reply(index),
            reply_markup=await next_markup(btn_cycle, chat_id),
        )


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
    labels,
    admin_ids,
):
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
            labels,
            admin_ids,
        )

    async def on_callback(callback):
        return await Nookie_Two.handle_callback(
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
            labels,
            handle_message,
        )

    return on_message, on_callback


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
    labels,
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
        labels,
        admin_ids,
    )
    dispatcher.message.register(handler, F.text)
    dispatcher.callback_query.register(callback)
