import os

import redis.asyncio as aioredis
from aiogram import Bot
from aiogram.types import ChatMemberAdministrator, ChatMemberOwner


VOICE = "voice"
VIDEO_NOTE = "video_note"
ANIMATION = "animation"
DEFAULT = "default"

TRANS_RU = "ru"
TRANS_EN = "en"

PREFIX_MODE = "mode"
PREFIX_PREV = "prev"
PREFIX_ROTATION = "rotation"
PREFIX_LANG = "lang"
PREFIX_TRANS = "trans"
SEP_USER = ":user:"
SEP_CHAT = ":chat:"
SEP_THREAD = ":thread:"


async def get_redis() -> aioredis.Redis:
    return aioredis.from_url(os.getenv("REDIS_URL"), decode_responses=True)


def _build_scope(chat_id: int, thread_id: int | None, user_id: int) -> str:
    if chat_id > 0:
        return f"{SEP_USER}{user_id}"
    if thread_id is not None:
        return f"{SEP_CHAT}{chat_id}{SEP_THREAD}{thread_id}"
    return f"{SEP_CHAT}{chat_id}"


def _mode_key(chat_id: int, thread_id: int | None, user_id: int) -> str:
    return f"{PREFIX_MODE}{_build_scope(chat_id, thread_id, user_id)}"


def _prev_key(chat_id: int, thread_id: int | None, user_id: int) -> str:
    return f"{PREFIX_PREV}{_build_scope(chat_id, thread_id, user_id)}"


def _rotation_key(chat_id: int, thread_id: int | None) -> str:
    if chat_id > 0:
        return f"{PREFIX_ROTATION}{SEP_USER}{chat_id}"
    if thread_id is not None:
        return f"{PREFIX_ROTATION}{SEP_CHAT}{chat_id}{SEP_THREAD}{thread_id}"
    return f"{PREFIX_ROTATION}{SEP_CHAT}{chat_id}"


def _lang_key(chat_id: int, thread_id: int | None, user_id: int) -> str:
    return f"{PREFIX_LANG}{_build_scope(chat_id, thread_id, user_id)}"


def _trans_key(chat_id: int, thread_id: int | None, user_id: int) -> str:
    return f"{PREFIX_TRANS}{_build_scope(chat_id, thread_id, user_id)}"


async def get_mode(chat_id: int, thread_id: int | None, user_id: int) -> str:
    r = await get_redis()
    mode = await r.get(_mode_key(chat_id, thread_id, user_id))
    await r.aclose()
    return mode or VIDEO_NOTE


async def get_prev_mode(
    chat_id: int, thread_id: int | None, user_id: int
) -> str | None:
    r = await get_redis()
    mode = await r.get(_prev_key(chat_id, thread_id, user_id))
    await r.aclose()
    return mode


async def set_mode(
    chat_id: int, thread_id: int | None, user_id: int, mode: str
) -> None:
    r = await get_redis()
    key = _mode_key(chat_id, thread_id, user_id)
    current = await r.get(key)
    if current is not None and current != mode:
        await r.set(_prev_key(chat_id, thread_id, user_id), current)
    await r.set(key, mode)
    await r.aclose()


async def get_next_reply_index(
    chat_id: int, thread_id: int | None
) -> int:
    r = await get_redis()
    index = await r.incr(_rotation_key(chat_id, thread_id))
    await r.aclose()
    return index - 1


async def get_lang(chat_id: int, thread_id: int | None, user_id: int) -> bool:
    r = await get_redis()
    value = await r.get(_lang_key(chat_id, thread_id, user_id))
    await r.aclose()
    return value == "1"


async def set_lang(
    chat_id: int, thread_id: int | None, user_id: int, enabled: bool
) -> None:
    r = await get_redis()
    await r.set(
        _lang_key(chat_id, thread_id, user_id), "1" if enabled else "0"
    )
    await r.aclose()


async def get_trans_lang(
    chat_id: int, thread_id: int | None, user_id: int
) -> str:
    r = await get_redis()
    value = await r.get(_trans_key(chat_id, thread_id, user_id))
    await r.aclose()
    return value or TRANS_EN


async def set_trans_lang(
    chat_id: int, thread_id: int | None, user_id: int, lang: str
) -> None:
    r = await get_redis()
    await r.set(_trans_key(chat_id, thread_id, user_id), lang)
    await r.aclose()


async def is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    member = await bot.get_chat_member(chat_id, user_id)
    return isinstance(member, (ChatMemberAdministrator, ChatMemberOwner))
