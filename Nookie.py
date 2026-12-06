from aiogram import F, Router
from freetrans import Translator

from bToN import (
    CALLS,
    FMTS,
    OWNER_COLORS,
    SUBMENU,
    build_keyboard,
    build_modes,
    build_owner_markup,
    get_formats,
    switch_mode,
    toggle_format,
)
from cAsh import (
    NOTICE_IDS,
    get_reply_index,
    get_state,
    reply_key,
    set_reply_index,
    set_state,
    state_key,
)
from MesSA import handle_download, is_blocked
from Reply import (
    ACTIVATE,
    ANIM,
    BACK,
    BOT_WORD,
    DEACTIVATE,
    DEFAULT,
    DIM,
    DOC,
    DOWN,
    EDIT,
    ENG,
    LANG,
    MODE,
    MUTE,
    NOT_OWNER,
    OWNER_NAMES,
    P16_9,
    P9_16,
    REPLIES,
    RUS,
    SUBMODE,
    UP,
    VIDEO,
    VNOTE,
)
from TrANs import BLOCKED_URL, adjust_case

rOuter = Router()


async def is_admin(message):
    if message.chat.type == "private":
        return True
    member = await message.bot.get_chat_member(
        message.chat.id, message.from_user.id
    )
    return member.status in ("administrator", "creator")


async def show_modes(message):
    if not await is_admin(message):
        return await reply(message)
    key = state_key(message, message.from_user.id)
    await set_state(key, owner=str(message.from_user.id))
    state = await get_state(key)
    await message.reply(MODE, reply_markup=build_modes(state["active"]))


async def show_formats(message):
    if not await is_admin(message):
        return await reply(message)
    key = state_key(message, message.from_user.id)
    await set_state(key, owner=str(message.from_user.id))
    state = await get_state(key)
    menu = message.text
    text = SUBMODE.format(menu)
    await message.reply(text, reply_markup=build_keyboard(state, menu))


async def handle_callback(call):
    shown, _, pressed = call.data.rpartition(":")
    if pressed not in CALLS:
        return await call.answer()
    key = state_key(call.message, call.from_user.id)
    state = await get_state(key)
    if call.message.chat.type != "private" and state.get("owner") != str(
        call.from_user.id
    ):
        return await call.answer(NOT_OWNER, show_alert=True)
    try:
        old = await get_state(key)
        state = dict(old)
        menu = shown
        if pressed == BACK:
            menu = ""
        elif pressed in (DOC, VIDEO):
            state["video"] = "0" if state["video"] == "1" else "1"
        elif pressed in FMTS:
            state[f"fmt:{menu}"] = ",".join(
                toggle_format(get_formats(state, menu), pressed)
            )
        elif pressed == LANG:
            menu = LANG
        elif pressed == DIM:
            menu = DIM
        elif pressed in (P16_9, P9_16):
            state["ratio"] = "" if state["ratio"] == pressed else pressed
            menu = DIM
        elif pressed in (UP, DOWN) and menu == DIM:
            state[f"fmt:{ANIM}"] = ",".join(
                toggle_format(get_formats(state, ANIM), pressed)
            )
            menu = DIM
        elif pressed == MUTE:
            state[f"fmt:{VNOTE}"] = ",".join(
                toggle_format(get_formats(state, VNOTE), pressed)
            )
            menu = VNOTE
        elif menu == LANG and pressed in (ACTIVATE, DEACTIVATE):
            state["lang_on"] = "0" if state["lang_on"] == "1" else "1"
        elif pressed == ENG:
            state["lang"] = "en"
            state["lang_on"] = "1"
        elif pressed == RUS:
            state["lang"] = "ru"
            state["lang_on"] = "1"
        elif pressed in SUBMENU:
            menu = pressed
        elif pressed in (ACTIVATE, DEACTIVATE):
            active, previous = switch_mode(state["active"], state["previous"], menu)
            state.update(active=active, previous=previous or "")
        if state != old or menu != shown:
            await set_state(key, **state)
            text = SUBMODE.format(menu) if menu else MODE
            await call.message.edit_text(
                text, reply_markup=build_keyboard(state, menu)
            )
    finally:
        await call.answer()


async def cycle_reply(message):
    user_id = message.from_user.id
    key = reply_key(message, user_id)
    skey = state_key(message, user_id)
    state = await get_state(skey)
    links = [i for i in NOTICE_IDS.split("/") if i]
    markup = build_owner_markup(state, links)
    idx = await get_reply_index(key)
    await message.reply(REPLIES[idx % len(REPLIES)], reply_markup=markup)
    await set_reply_index(key, (idx + 1) % len(REPLIES))
    name_idx = str((int(state["owner_name_idx"]) + 1) % len(OWNER_NAMES))
    color_idx = str((int(state["owner_color_idx"]) + 1) % len(OWNER_COLORS))
    link_idx = state["owner_link_idx"]
    if links:
        link_idx = str((int(link_idx) + 1) % len(links))
    await set_state(
        skey,
        owner_name_idx=name_idx,
        owner_color_idx=color_idx,
        owner_link_idx=link_idx,
    )


async def reply(message):
    user_id = message.from_user.id
    private = message.chat.type == "private"
    if not private and message.text.strip() == BOT_WORD:
        return await cycle_reply(message)
    if is_blocked(message.text):
        if private:
            return await cycle_reply(message)
        return
    key = state_key(message, user_id)
    state = await get_state(key)
    if state.get("lang_on") == "1":
        async with Translator() as translator:
            result = await translator.translate(
                message.text, dest=state.get("lang", "en")
            )
        return await message.reply(adjust_case(result.text))
    return await cycle_reply(message)


rOuter.message.register(show_modes, F.text == EDIT)
rOuter.message.register(
    handle_download,
    F.text.regexp(r"^https?://\S+$") & ~F.text.regexp(BLOCKED_URL),
)
rOuter.message.register(show_formats, F.text.in_({VNOTE, ANIM, LANG}))
rOuter.message.register(reply, F.text)
rOuter.callback_query.register(handle_callback)
