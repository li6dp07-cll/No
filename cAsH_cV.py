import json

from cAsH_Two import CACHE_PREFIX, StorageBase, _build


def _parse_json_dict(value: str | None) -> dict | None:
    if not value or not value.startswith("{"):
        return None
    try:
        data = json.loads(value)
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _default_flags() -> dict:
    return {
        "enabled": False,
        "landscape": False,
        "portrait": False,
        "flip_left": False,
        "double_rotate": False,
        "crop_ratio": "none",
        "crop_type": "none",
        "crop_pos": "center",
        "crop_alt": False,
        "mute_audio": False,
        "reencode": True,
    }


def _encode_flags(settings: dict) -> str:
    return json.dumps(settings, ensure_ascii=False, separators=(",", ":"))


def _decode_flags(value: str) -> dict:
    base = _default_flags()
    if value.startswith("{"):
        data = _parse_json_dict(value)
        if data:
            for key in base:
                if key in data:
                    base[key] = data[key]
            if base["crop_pos"] not in ("center", "top", "bottom"):
                base["crop_pos"] = "center"
        return base
    parts = value.split(",")
    if len(parts) < 6:
        return base
    base.update(
        {
            "enabled": parts[0] == "1",
            "landscape": parts[1] == "1",
            "portrait": parts[2] == "1",
            "flip_left": parts[3] == "1",
        }
    )
    if len(parts) >= 8:
        base["double_rotate"] = parts[4] == "1"
        base["crop_ratio"] = parts[5] if parts[5] != "none" else "none"
        base["crop_type"] = parts[6] if parts[6] != "none" else "none"
        if len(parts) >= 9:
            pos = parts[7]
            base["crop_pos"] = pos if pos in ("center", "top", "bottom") else "center"
            base["crop_alt"] = parts[8] == "1"
        if len(parts) >= 10:
            base["mute_audio"] = parts[9] == "1"
    elif len(parts) == 7:
        base["crop_ratio"] = parts[4] if parts[4] != "none" else "none"
        base["crop_type"] = parts[5] if parts[5] != "none" else "none"
    else:
        base["crop_ratio"] = parts[4] if parts[4] != "none" else "none"
    return base


class FlagSettings(StorageBase):
    prefix = ""

    async def get(self, mode_key: str) -> dict:
        value = await self._get(CACHE_PREFIX + f"{self.prefix}:{mode_key}")
        return _decode_flags(value) if value else _default_flags()

    async def set(self, mode_key: str, settings: dict) -> None:
        await self._set(
            CACHE_PREFIX + f"{self.prefix}:{mode_key}", _encode_flags(settings)
        )


class AnimationSettings(FlagSettings):
    prefix = "animation"


class NoteSettings(FlagSettings):
    prefix = "note"


class DefaultSettings(StorageBase):
    async def get(self, mode_key: str) -> dict:
        value = await self._get(CACHE_PREFIX + f"default:{mode_key}")
        if not value:
            return {"enabled": False, "send_as": "document"}
        if value.startswith("{"):
            data = _parse_json_dict(value)
            if not data:
                return {"enabled": False, "send_as": "document"}
            send_as = data.get("send_as", "document")
            if send_as not in ("document", "video"):
                send_as = "document"
            return {"enabled": bool(data.get("enabled", False)), "send_as": send_as}
        parts = value.split(",")
        return {
            "enabled": parts[0] == "1",
            "send_as": (
                parts[1]
                if len(parts) > 1 and parts[1] in ("document", "video")
                else "document"
            ),
        }

    async def set(self, mode_key: str, settings: dict) -> None:
        value = json.dumps(
            {
                "enabled": bool(settings.get("enabled", False)),
                "send_as": (
                    "video" if settings.get("send_as") == "video" else "document"
                ),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        await self._set(CACHE_PREFIX + f"default:{mode_key}", value)


class MergeStorage(StorageBase):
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


class NoteReplyStorage(StorageBase):
    async def has(self, user_id: int) -> bool:
        return await self._get(CACHE_PREFIX + f"note_reply:{user_id}") is not None

    async def attempts(self, user_id: int) -> int:
        value = await self._get(CACHE_PREFIX + f"note_reply_attempts:{user_id}")
        return int(value) if value else 0

    async def bump_attempts(self, user_id: int) -> int:
        count = await self.attempts(user_id) + 1
        await self._set(CACHE_PREFIX + f"note_reply_attempts:{user_id}", str(count))
        return count

    async def set(self, user_id: int, file_id: str) -> None:
        await self._set(CACHE_PREFIX + f"note_reply:{user_id}", file_id)
        await self._set(CACHE_PREFIX + f"note_reply_attempts:{user_id}", "0")

    async def get(self, user_id: int) -> str | None:
        return await self._get(CACHE_PREFIX + f"note_reply:{user_id}")

    async def clear(self, user_id: int) -> None:
        await self._del(CACHE_PREFIX + f"note_reply:{user_id}")
        await self._del(CACHE_PREFIX + f"note_reply_attempts:{user_id}")


















class AdminMediaStateStorage(StorageBase):
    def _key(self, chat_id: int, user_id: int) -> str:
        return CACHE_PREFIX + f"state_admin_media:{chat_id}:{user_id}"

    async def get(self, state_key: tuple[int, int]) -> int | None:
        value = await self._get(self._key(*state_key))
        return int(value) if value is not None else None

    async def set(self, state_key: tuple[int, int], attempts: int) -> None:
        await self._set(self._key(*state_key), str(attempts))

    async def clear(self, state_key: tuple[int, int]) -> None:
        await self._del(self._key(*state_key))


class JsonStateStorage(StorageBase):
    prefix = ""

    def _key(self, chat_id: int, user_id: int) -> str:
        return CACHE_PREFIX + f"{self.prefix}:{chat_id}:{user_id}"

    async def get(self, state_key: tuple[int, int]) -> dict | None:
        return _parse_json_dict(await self._get(self._key(*state_key)))

    async def set(self, state_key: tuple[int, int], state: dict) -> None:
        value = json.dumps(state, ensure_ascii=False, separators=(',', ':'))
        await self._set(self._key(*state_key), value)

    async def clear(self, state_key: tuple[int, int]) -> None:
        await self._del(self._key(*state_key))


class MsgStateStorage(JsonStateStorage):
    prefix = "state_msg"


class LabelStateStorage(JsonStateStorage):
    prefix = "state_label"


class EditStateStorage(StorageBase):
    def _key(self, user_id: int) -> str:
        return CACHE_PREFIX + f"state_edit:{user_id}"

    async def get(self, user_id: int) -> dict | None:
        return _parse_json_dict(await self._get(self._key(user_id)))

    async def set(self, user_id: int, state: dict) -> None:
        value = json.dumps(state, ensure_ascii=False, separators=(',', ':'))
        await self._set(self._key(user_id), value)

    async def clear(self, user_id: int) -> None:
        await self._del(self._key(user_id))
