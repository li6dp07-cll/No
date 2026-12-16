import asyncio
import hashlib

import redis.asyncio as aioredis
from aiogram.fsm.storage.redis import RedisStorage

MAX_CONCURRENT = 2
MAX_WAITING = 3
CACHE_PREFIX = "voice:"
FILE_ID_TTL = None
PENDING_MESSAGES = {}


async def safe_delete(message):
    try:
        await message.delete()
    except Exception:
        pass


def get_mode_key(message):
    chat_id = message.chat.id
    user_id = message.from_user.id if message.from_user else 0
    return chat_id, user_id, str(chat_id)


def _hash_key(value):
    return hashlib.sha256(value.encode()).hexdigest()


class ChatQueue:
    def __init__(self):
        self._sems = {}
        self._waiting = {}
        self._locks = {}

    def _lock(self, chat_id):
        if chat_id not in self._locks:
            self._locks[chat_id] = asyncio.Lock()
        return self._locks[chat_id]

    def _sem(self, chat_id):
        if chat_id not in self._sems:
            self._sems[chat_id] = asyncio.Semaphore(MAX_CONCURRENT)
        return self._sems[chat_id]

    async def acquire(self, chat_id):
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

    def release(self, chat_id):
        self._sem(chat_id).release()


class FFmpegQueue:
    def __init__(self):
        self._locks = {}

    def _lock(self, key):
        if key not in self._locks:
            self._locks[key] = asyncio.Lock()
        return self._locks[key]

    async def acquire(self, key):
        await self._lock(key).acquire()

    def release(self, key):
        lock = self._locks.get(key)
        if lock and lock.locked():
            lock.release()


class RedisBase:
    def __init__(self, client):
        self._client = client
        self._memory = {}

    async def _get(self, key):
        if self._client:
            value = await self._client.get(key)
            return value.decode() if value else None
        return self._memory.get(key)

    async def _set(self, key, value, ttl=None):
        if self._client:
            if ttl:
                await self._client.set(key, value, ex=ttl)
            else:
                await self._client.set(key, value)
        else:
            self._memory[key] = value

    async def _del(self, key):
        if self._client:
            await self._client.delete(key)
        else:
            self._memory.pop(key, None)


class ModeStorage(RedisBase):
    async def get(self, mode_key):
        return await self._get(CACHE_PREFIX + f"mode:{mode_key}") or "voice"

    async def set(self, mode_key, mode):
        await self._set(CACHE_PREFIX + f"mode:{mode_key}", mode)

    async def get_previous(self, mode_key):
        return await self._get(CACHE_PREFIX + f"prev_mode:{mode_key}")

    async def set_previous(self, mode_key, mode):
        await self._set(CACHE_PREFIX + f"prev_mode:{mode_key}", mode)


class LangStorage(RedisBase):
    async def get(self, mode_key):
        return await self._get(CACHE_PREFIX + f"lang:{mode_key}") == "1"

    async def set(self, mode_key, active):
        await self._set(CACHE_PREFIX + f"lang:{mode_key}", "1" if active else "0")


class LangCodeStorage(RedisBase):
    async def get(self, mode_key):
        return await self._get(CACHE_PREFIX + f"lang_code:{mode_key}") or "en"

    async def set(self, mode_key, code):
        await self._set(CACHE_PREFIX + f"lang_code:{mode_key}", code)


class ReplyCounter(RedisBase):
    async def next_index(self, user_id, size):
        key = CACHE_PREFIX + f"reply:{user_id}"
        value = await self._get(key)
        index = int(value) if value else 0
        await self._set(key, str((index + 1) % size))
        return index


class AdtStorage(RedisBase):
    async def get_messages(self, mode_key):
        value = await self._get(CACHE_PREFIX + f"adt:{mode_key}")
        return [int(item) for item in value.split(",") if item] if value else []

    async def save_messages(self, mode_key, message_ids):
        await self._set(CACHE_PREFIX + f"adt:{mode_key}", ",".join(map(str, message_ids)))


class ButtonCycleStorage(RedisBase):
    async def get_index(self, chat_id):
        value = await self._get(CACHE_PREFIX + f"btn_cycle:{chat_id}")
        return int(value) if value else 0

    async def advance(self, chat_id, total):
        index = await self.get_index(chat_id)
        await self._set(CACHE_PREFIX + f"btn_cycle:{chat_id}", str((index + 1) % total))


def _redis_client(url):
    if not url:
        return None
    return aioredis.from_url(url, health_check_interval=48, socket_keepalive=True)


def build_storage(url):
    return RedisStorage.from_url(url, health_check_interval=48, socket_keepalive=True) if url else None


def _build(cls, url):
    return cls(_redis_client(url))


def build_counter(url):
    return _build(ReplyCounter, url)


def build_modes(url):
    return _build(ModeStorage, url)


def build_adt(url):
    return _build(AdtStorage, url)


def build_lang(url):
    return _build(LangStorage, url)


def build_lang_code(url):
    return _build(LangCodeStorage, url)


def build_btn_cycle(url):
    return _build(ButtonCycleStorage, url)


queue = ChatQueue()
ffmpeg_queue = FFmpegQueue()
