from redis.asyncio import Redis

from Reply import VNOTE

NOTICE_IDS: str = ""

db: Redis | None = None

DEFAULTS = {
    "active": VNOTE,
    "previous": "",
    "video": "0",
    "lang": "en",
    "lang_on": "0",
    "ratio": "",
    "owner": "0",
    "owner_name_idx": "0",
    "owner_color_idx": "0",
    "owner_link_idx": "0",
}


def set_notice_ids(ids: str):
    global NOTICE_IDS
    NOTICE_IDS = ids


def init_db(url: str) -> Redis:
    global db
    db = Redis.from_url(url, decode_responses=True)
    return db


def state_key(message, user_id):
    chat = message.chat
    if chat.type == "private":
        return f"{chat.id}:{user_id}"
    if message.is_topic_message and message.message_thread_id:
        return f"{chat.id}:{message.message_thread_id}"
    return str(chat.id)


def reply_key(message, user_id):
    return f"reply:{message.chat.id}:{user_id}"


async def get_state(key):
    return {**DEFAULTS, **(await db.hgetall(key))}


async def set_state(key, **fields):
    await db.hset(key, mapping=fields)


async def get_reply_index(key):
    return int((await db.hget(key, "reply")) or 0)


async def set_reply_index(key, idx):
    await db.hset(key, "reply", str(idx))


async def get_file_id(key):
    return await db.hget(key, "file_id")


async def set_file_id(key, file_id):
    await db.hset(key, "file_id", file_id)
