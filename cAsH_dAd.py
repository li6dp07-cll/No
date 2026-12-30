import json

from cAsH import VALID_ADMIN_MEDIA_KINDS, VALID_BOT_MSG_KINDS
from cAsH_Two import CACHE_PREFIX, StorageBase, _build
from cAsH_cV import (
    AdminMediaStateStorage,
    AnimationSettings,
    DefaultSettings,
    EditStateStorage,
    LabelStateStorage,
    MergeStorage,
    MsgStateStorage,
    NoteReplyStorage,
    NoteSettings,
    _parse_json_dict,
)

EDIT_STATE = EditStateStorage(None)
LABEL_STATE = LabelStateStorage(None)
ADMIN_MEDIA_STATE = AdminMediaStateStorage(None)
MSG_STATE = MsgStateStorage(None)


def init_states(url: str | None) -> None:
    global EDIT_STATE, LABEL_STATE, ADMIN_MEDIA_STATE, MSG_STATE
    EDIT_STATE = _build(EditStateStorage, url)
    LABEL_STATE = _build(LabelStateStorage, url)
    ADMIN_MEDIA_STATE = _build(AdminMediaStateStorage, url)
    MSG_STATE = _build(MsgStateStorage, url)
_ADMIN_MEDIA: list = [None, None, False]
_BOT_MSGS: dict[str, dict] = {}
_SENT_MSG_KEYS: dict[tuple[int, int], str] = {}
_MAX_SENT_TRACK = 2000


def record_sent_msg(chat_id: int, message_id: int, key: str) -> None:
    if len(_SENT_MSG_KEYS) >= _MAX_SENT_TRACK:
        oldest = next(iter(_SENT_MSG_KEYS))
        _SENT_MSG_KEYS.pop(oldest, None)
    _SENT_MSG_KEYS[(chat_id, message_id)] = key


def get_tracked_msg_key(chat_id: int, message_id: int) -> str | None:
    return _SENT_MSG_KEYS.get((chat_id, message_id))


def get_admin_media() -> tuple[str | None, str | None, bool]:
    return _ADMIN_MEDIA[0], _ADMIN_MEDIA[1], bool(_ADMIN_MEDIA[2])


def set_admin_media_cache(kind: str | None, file_id: str | None, spoiler: bool) -> None:
    _ADMIN_MEDIA[0] = kind
    _ADMIN_MEDIA[1] = file_id
    _ADMIN_MEDIA[2] = bool(spoiler)


async def load_admin_media(admin_media) -> None:
    kind, file_id, spoiler = await admin_media.get()
    set_admin_media_cache(kind, file_id, spoiler)


def get_bot_msg_cache(key: str) -> dict | None:
    return _BOT_MSGS.get(key)


def set_bot_msg_cache(key: str, entry: dict) -> None:
    _BOT_MSGS[key] = entry


def pop_bot_msg_cache(key: str) -> None:
    _BOT_MSGS.pop(key, None)


def iter_bot_msg_cache():
    return _BOT_MSGS.items()


def export_bot_msgs_payload() -> dict:
    return {key: dict(entry) for key, entry in _BOT_MSGS.items()}


async def reset_label_state(state_key: tuple[int, int]) -> None:
    await LABEL_STATE.clear(state_key)


async def reset_media_and_msg_state(state_key: tuple[int, int]) -> None:
    await ADMIN_MEDIA_STATE.clear(state_key)
    await MSG_STATE.clear(state_key)


class LabelStorage(StorageBase):
    async def get(self, key: str) -> tuple[str | None, str | None, str | None]:
        value = await self._get(CACHE_PREFIX + f"label:{key}")
        if not value:
            return None, None, None
        if value.startswith("{"):
            data = _parse_json_dict(value)
            if not data:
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


class AdminMediaStorage(StorageBase):
    async def get(self) -> tuple[str | None, str | None, bool]:
        data = _parse_json_dict(await self._get(CACHE_PREFIX + "admin_media"))
        if not data:
            return None, None, False
        kind = data.get("kind")
        file_id = data.get("file_id")
        if (
            kind not in VALID_ADMIN_MEDIA_KINDS
            or not isinstance(file_id, str)
            or not file_id
        ):
            return None, None, False
        return kind, file_id, bool(data.get("spoiler", False))

    async def set(self, kind: str, file_id: str, spoiler: bool = False) -> None:
        value = json.dumps(
            {"kind": kind, "file_id": file_id, "spoiler": bool(spoiler)},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        await self._set(CACHE_PREFIX + "admin_media", value)


class BotMessageStorage(StorageBase):
    async def get(self, key: str) -> dict | None:
        data = _parse_json_dict(await self._get(CACHE_PREFIX + f"bot_msg:{key}"))
        if not data:
            return None
        kind = data.get("kind")
        if kind not in VALID_BOT_MSG_KINDS:
            return None
        file_id = data.get("file_id", "")
        text = data.get("text", "")
        if kind == "text" and (not isinstance(text, str) or not text):
            return None
        if kind != "text" and (not isinstance(file_id, str) or not file_id):
            return None
        return {
            "kind": kind,
            "file_id": file_id if isinstance(file_id, str) else "",
            "text": text if isinstance(text, str) else "",
            "raw": data.get("raw", "") if isinstance(data.get("raw"), str) else "",
            "spoiler": bool(data.get("spoiler", False)),
            "slots": int(data.get("slots", 0))
            if isinstance(data.get("slots"), int)
            else 0,
        }

    async def set(self, key: str, entry: dict) -> None:
        value = json.dumps(entry, ensure_ascii=False, separators=(",", ":"))
        await self._set(CACHE_PREFIX + f"bot_msg:{key}", value)

    async def delete(self, key: str) -> None:
        await self._del(CACHE_PREFIX + f"bot_msg:{key}")


def build_labels(url: str | None) -> LabelStorage:
    return _build(LabelStorage, url)


def build_admin_media(url: str | None) -> AdminMediaStorage:
    return _build(AdminMediaStorage, url)


def build_bot_msgs(url: str | None) -> BotMessageStorage:
    return _build(BotMessageStorage, url)


class AdtStorage(StorageBase):
    async def get_messages(self, mode_key: str) -> list[int]:
        value = await self._get(CACHE_PREFIX + f"adt:{mode_key}")
        return [int(item) for item in value.split(",") if item] if value else []

    async def save_messages(self, mode_key: str, message_ids: list[int]) -> None:
        await self._set(
            CACHE_PREFIX + f"adt:{mode_key}", ",".join(map(str, message_ids))
        )


class AllowedStorage(StorageBase):
    async def is_allowed(self, target_id: int) -> bool:
        return await self._get(CACHE_PREFIX + f"allow:{target_id}") == "1"

    async def allow(self, target_id: int) -> None:
        await self._set(CACHE_PREFIX + f"allow:{target_id}", "1")


def build_animation(url: str | None) -> AnimationSettings:
    return _build(AnimationSettings, url)


def build_note(url: str | None) -> NoteSettings:
    return _build(NoteSettings, url)


def build_default(url: str | None) -> DefaultSettings:
    return _build(DefaultSettings, url)


def build_merge(url: str | None) -> MergeStorage:
    return _build(MergeStorage, url)


def build_note_reply(url: str | None) -> NoteReplyStorage:
    return _build(NoteReplyStorage, url)


def build_adt(url: str | None) -> AdtStorage:
    return _build(AdtStorage, url)


def build_allowed(url: str | None) -> AllowedStorage:
    return _build(AllowedStorage, url)

