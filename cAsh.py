import asyncio
import hashlib
import json
import logging
import time

import redis.asyncio as aioredis
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import Message

log = logging.getLogger("voicebot")
MAX_CONCURRENT = 2
MAX_WAITING = 3
CACHE_PREFIX = "voice:"
FILE_ID_TTL = None
PENDING_MESSAGES: dict[int, object] = {}


async def safe_delete(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        pass


def get_mode_key(message: Message) -> tuple[int, int, str]:
    chat_id = message.chat.id
    user_id = message.from_user.id if message.from_user else 0
    return chat_id, user_id, str(chat_id)


def _hash_key(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class ChatQueue:
    def __init__(self) -> None:
        self._sems: dict[int, asyncio.Semaphore] = {}
        self._waiting: dict[int, int] = {}
        self._locks: dict[int, asyncio.Lock] = {}

    def _lock(self, chat_id: int) -> asyncio.Lock:
        if chat_id not in self._locks:
            self._locks[chat_id] = asyncio.Lock()
        return self._locks[chat_id]

    def _sem(self, chat_id: int) -> asyncio.Semaphore:
        if chat_id not in self._sems:
            self._sems[chat_id] = asyncio.Semaphore(MAX_CONCURRENT)
        return self._sems[chat_id]

    async def acquire(self, chat_id: int) -> tuple[bool, bool]:
        sem = self._sem(chat_id)
        if sem.locked():
            async with self._lock(chat_id):
                if self._waiting.get(chat_id, 0) >= MAX_WAITING:
                    return False, False
                self._waiting[chat_id] = self._waiting.get(chat_id, 0) + 1
            try:
                await sem.acquire()
            except asyncio.CancelledError:
                async with self._lock(chat_id):
                    self._waiting[chat_id] = max(0, self._waiting[chat_id] - 1)
                raise
            async with self._lock(chat_id):
                self._waiting[chat_id] = max(0, self._waiting[chat_id] - 1)
            return True, True
        await sem.acquire()
        return True, False

    def release(self, chat_id: int) -> None:
        self._sem(chat_id).release()


class FFmpegQueue:
    def __init__(self) -> None:
        self._locks: dict[tuple, asyncio.Lock] = {}

    def _lock(self, key: tuple) -> asyncio.Lock:
        if key not in self._locks:
            self._locks[key] = asyncio.Lock()
        return self._locks[key]

    async def acquire(self, key: tuple) -> None:
        await self._lock(key).acquire()

    def release(self, key: tuple) -> None:
        lock = self._locks.get(key)
        if lock and lock.locked():
            lock.release()


class RedisBase:
    def __init__(self, client: aioredis.Redis | None) -> None:
        self._client = client
        self._memory: dict[str, tuple[str, float | None]] = {}

    async def _get(self, key: str) -> str | None:
        if self._client:
            value = await self._client.get(key)
            return value.decode() if value else None
        entry = self._memory.get(key)
        if not entry:
            return None
        value, expires = entry
        if expires is not None and time.monotonic() > expires:
            self._memory.pop(key, None)
            return None
        return value

    async def _set(self, key: str, value: str, ttl: int | None = None) -> None:
        if self._client:
            if ttl:
                await self._client.set(key, value, ex=ttl)
            else:
                await self._client.set(key, value)
        else:
            expires = time.monotonic() + ttl if ttl else None
            self._memory[key] = (value, expires)

    async def _del(self, key: str) -> None:
        if self._client:
            await self._client.delete(key)
        else:
            self._memory.pop(key, None)


class ModeStorage(RedisBase):
    async def get(self, mode_key: str) -> str:
        return await self._get(CACHE_PREFIX + f"mode:{mode_key}") or "voice"

    async def set(self, mode_key: str, mode: str) -> None:
        await self._set(CACHE_PREFIX + f"mode:{mode_key}", mode)

    async def get_previous(self, mode_key: str) -> str | None:
        return await self._get(CACHE_PREFIX + f"prev_mode:{mode_key}")

    async def set_previous(self, mode_key: str, mode: str) -> None:
        await self._set(CACHE_PREFIX + f"prev_mode:{mode_key}", mode)


class LangStorage(RedisBase):
    async def get(self, mode_key: str) -> bool:
        return await self._get(CACHE_PREFIX + f"lang:{mode_key}") == "1"

    async def set(self, mode_key: str, active: bool) -> None:
        await self._set(CACHE_PREFIX + f"lang:{mode_key}", "1" if active else "0")


class LangCodeStorage(RedisBase):
    async def get(self, mode_key: str) -> str:
        return await self._get(CACHE_PREFIX + f"lang_code:{mode_key}") or "en"

    async def set(self, mode_key: str, code: str) -> None:
        await self._set(CACHE_PREFIX + f"lang_code:{mode_key}", code)


class ReplyCounter(RedisBase):
    async def next_index(self, user_id: int, size: int) -> int:
        key = CACHE_PREFIX + f"reply:{user_id}"
        value = await self._get(key)
        index = int(value) if value else 0
        await self._set(key, str((index + 1) % size))
        return index


class AdtStorage(RedisBase):
    async def get_messages(self, mode_key: str) -> list[int]:
        value = await self._get(CACHE_PREFIX + f"adt:{mode_key}")
        return [int(item) for item in value.split(",") if item] if value else []

    async def save_messages(self, mode_key: str, message_ids: list[int]) -> None:
        await self._set(CACHE_PREFIX + f"adt:{mode_key}", ",".join(map(str, message_ids)))


class ButtonCycleStorage(RedisBase):
    async def get_index(self, chat_id: int) -> int:
        value = await self._get(CACHE_PREFIX + f"btn_cycle:{chat_id}")
        return int(value) if value else 0

    async def advance(self, chat_id: int, total: int) -> int:
        index = await self.get_index(chat_id)
        await self._set(
            CACHE_PREFIX + f"btn_cycle:{chat_id}", str((index + 1) % total)
        )
        return index


class MergeStorage(RedisBase):
    async def has(self, user_id: int) -> bool:
        return await self._get(CACHE_PREFIX + f"merge:{user_id}") is not None

    async def attempts(self, user_id: int) -> int:
        value = await self._get(CACHE_PREFIX + f"merge_attempts:{user_id}")
        return int(value) if value else 0

    async def bump_attempts(self, user_id: int) -> int:
        count = await self.attempts(user_id) + 1
        await self._set(CACHE_PREFIX + f"merge_attempts:{user_id}", str(count))
        return count

    async def set(
        self,
        user_id: int,
        file_id: str,
        message_id: int,
        audio_type: str = "voice",
        shortest: bool = False,
    ) -> None:
        await self._set(
            CACHE_PREFIX + f"merge:{user_id}",
            f"{message_id}:{file_id}:{audio_type}:{'1' if shortest else '0'}",
        )
        await self._set(CACHE_PREFIX + f"merge_attempts:{user_id}", "0")

    async def get(self, user_id: int) -> tuple[int, str, str, bool] | None:
        value = await self._get(CACHE_PREFIX + f"merge:{user_id}")
        if not value:
            return None
        parts = value.split(":", 3)
        if len(parts) < 2:
            return None
        try:
            message_id = int(parts[0])
        except ValueError:
            return None
        file_id = parts[1]
        audio_type = parts[2] if len(parts) > 2 else "voice"
        shortest = parts[3] == "1" if len(parts) > 3 else False
        return message_id, file_id, audio_type, shortest

    async def toggle_shortest(self, user_id: int) -> bool | None:
        stored = await self.get(user_id)
        if not stored:
            return None
        message_id, file_id, audio_type, shortest = stored
        new_shortest = not shortest
        await self._set(
            CACHE_PREFIX + f"merge:{user_id}",
            f"{message_id}:{file_id}:{audio_type}:{'1' if new_shortest else '0'}",
        )
        return new_shortest

    async def clear(self, user_id: int) -> None:
        await self._del(CACHE_PREFIX + f"merge:{user_id}")
        await self._del(CACHE_PREFIX + f"merge_attempts:{user_id}")


class LabelStorage(RedisBase):
    async def get(self, key: str) -> tuple[str | None, str | None, str | None]:
        value = await self._get(CACHE_PREFIX + f"label:{key}")
        if not value:
            return None, None, None
        if value.startswith("{"):
            try:
                data = json.loads(value)
            except (ValueError, TypeError):
                return None, None, None
            if not isinstance(data, dict):
                return None, None, None
            text = data.get("text")
            emoji = data.get("emoji")
            fallback = data.get("fallback")
            return (
                text if isinstance(text, str) else None,
                emoji if isinstance(emoji, str) and emoji else None,
                fallback if isinstance(fallback, str) and fallback else None,
            )
        if "|" in value:
            text, emoji_id = value.split("|", 1)
            return text, emoji_id or None, None
        return value, None, None

    async def set(
        self,
        key: str,
        text: str,
        emoji_id: str | None = None,
        fallback: str | None = None,
    ) -> None:
        value = json.dumps(
            {
                "text": text,
                "emoji": emoji_id or "",
                "fallback": fallback or "",
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        await self._set(CACHE_PREFIX + f"label:{key}", value)


def _redis_client(url: str | None) -> aioredis.Redis | None:
    if not url:
        return None
    return aioredis.from_url(url, health_check_interval=48, socket_keepalive=True)


def build_storage(url: str | None) -> RedisStorage | None:
    return (
        RedisStorage.from_url(
            url, health_check_interval=48, socket_keepalive=True
        )
        if url
        else None
    )


def _build(cls, url: str | None):
    return cls(_redis_client(url))


def build_counter(url: str | None) -> ReplyCounter:
    return _build(ReplyCounter, url)


def build_modes(url: str | None) -> ModeStorage:
    return _build(ModeStorage, url)


def build_adt(url: str | None) -> AdtStorage:
    return _build(AdtStorage, url)


def build_lang(url: str | None) -> LangStorage:
    return _build(LangStorage, url)


def build_lang_code(url: str | None) -> LangCodeStorage:
    return _build(LangCodeStorage, url)


def build_btn_cycle(url: str | None) -> ButtonCycleStorage:
    return _build(ButtonCycleStorage, url)


def build_merge(url: str | None) -> MergeStorage:
    return _build(MergeStorage, url)


def build_labels(url: str | None) -> LabelStorage:
    return _build(LabelStorage, url)


queue = ChatQueue()
ffmpeg_queue = FFmpegQueue()
