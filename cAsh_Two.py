import json

from cAsh import CACHE_PREFIX, FILE_ID_TTL, RedisBase, _build, _hash_key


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
    }


def _encode_flags(settings: dict) -> str:
    return json.dumps(settings, ensure_ascii=False, separators=(",", ":"))


def _decode_flags(value: str) -> dict:
    base = _default_flags()
    if value.startswith("{"):
        try:
            data = json.loads(value)
        except (ValueError, TypeError):
            return base
        if isinstance(data, dict):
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


class FlagSettings(RedisBase):
    prefix = ""

    async def get(self, mode_key: str) -> dict:
        value = await self._get(CACHE_PREFIX + f"{self.prefix}:{mode_key}")
        return _decode_flags(value) if value else _default_flags()

    async def set(self, mode_key: str, settings: dict) -> None:
        await self._set(CACHE_PREFIX + f"{self.prefix}:{mode_key}", _encode_flags(settings))


class AnimationSettings(FlagSettings):
    prefix = "animation"


class NoteSettings(FlagSettings):
    prefix = "note"


class DefaultSettings(RedisBase):
    async def get(self, mode_key: str) -> dict:
        value = await self._get(CACHE_PREFIX + f"default:{mode_key}")
        if not value:
            return {"enabled": False, "send_as": "document"}
        if value.startswith("{"):
            try:
                data = json.loads(value)
            except (ValueError, TypeError):
                return {"enabled": False, "send_as": "document"}
            if not isinstance(data, dict):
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


class FileIdCache(RedisBase):
    @staticmethod
    def _signature(mode: str, settings: dict | None) -> str:
        if mode in ("animation", "note") and settings:
            return (
                f"{mode}:"
                + json.dumps(
                    settings,
                    sort_keys=True,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            )
        if mode == "default" and settings:
            return (
                "default:"
                + json.dumps(
                    settings,
                    sort_keys=True,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            )
        return mode

    @staticmethod
    def key(url: str, mode: str, settings: dict | None = None) -> str:
        return (
            CACHE_PREFIX
            + "file_id:"
            + _hash_key(f"{url}|{FileIdCache._signature(mode, settings)}")
        )

    async def get(self, url: str, mode: str, settings: dict | None = None) -> str | None:
        return await self._get(self.key(url, mode, settings))

    async def set(
        self, url: str, mode: str, file_id: str, settings: dict | None = None
    ) -> None:
        await self._set(self.key(url, mode, settings), file_id, ttl=FILE_ID_TTL)

    async def delete(self, url: str, mode: str, settings: dict | None = None) -> None:
        await self._del(self.key(url, mode, settings))

    @staticmethod
    def source_key(source_file_id: str, action: str, detail: str, signature: str) -> str:
        return CACHE_PREFIX + "src_id:" + _hash_key(
            f"{source_file_id}|{action}|{detail}|{signature}"
        )

    async def get_by_source(
        self,
        source_file_id: str,
        action: str,
        detail: str,
        settings: dict | None = None,
        mode: str = "",
    ) -> str | None:
        sig = self._signature(mode, settings) if mode else "plain"
        return await self._get(self.source_key(source_file_id, action, detail, sig))

    async def set_by_source(
        self,
        source_file_id: str,
        action: str,
        detail: str,
        file_id: str,
        settings: dict | None = None,
        mode: str = "",
    ) -> None:
        sig = self._signature(mode, settings) if mode else "plain"
        await self._set(
            self.source_key(source_file_id, action, detail, sig),
            file_id,
            ttl=FILE_ID_TTL,
        )

    async def delete_by_source(
        self,
        source_file_id: str,
        action: str,
        detail: str,
        settings: dict | None = None,
        mode: str = "",
    ) -> None:
        sig = self._signature(mode, settings) if mode else "plain"
        await self._del(self.source_key(source_file_id, action, detail, sig))


class AllowedStorage(RedisBase):
    async def is_allowed(self, target_id: int) -> bool:
        return await self._get(CACHE_PREFIX + f"allow:{target_id}") == "1"

    async def allow(self, target_id: int) -> None:
        await self._set(CACHE_PREFIX + f"allow:{target_id}", "1")


class PendingStorage(RedisBase):
    async def recently_notified(self, target_id: int) -> bool:
        return await self._get(CACHE_PREFIX + f"pending:{target_id}") is not None

    async def mark(self, target_id: int) -> None:
        await self._set(CACHE_PREFIX + f"pending:{target_id}", "1", ttl=6 * 60 * 60)


class RestrictStorage(RedisBase):
    async def is_restricted(self, mode_key: str) -> bool:
        return await self._get(CACHE_PREFIX + f"restrict:{mode_key}") == "1"

    async def set_restricted(self, mode_key: str, active: bool) -> None:
        await self._set(CACHE_PREFIX + f"restrict:{mode_key}", "1" if active else "0")


class CleanStorage(RedisBase):
    async def is_clean(self, mode_key: str) -> bool:
        return await self._get(CACHE_PREFIX + f"clean:{mode_key}") == "1"

    async def set_clean(self, mode_key: str, active: bool) -> None:
        await self._set(CACHE_PREFIX + f"clean:{mode_key}", "1" if active else "0")


def build_animation(url: str | None) -> AnimationSettings:
    return _build(AnimationSettings, url)


def build_note(url: str | None) -> NoteSettings:
    return _build(NoteSettings, url)


def build_default(url: str | None) -> DefaultSettings:
    return _build(DefaultSettings, url)


def build_file_cache(url: str | None) -> FileIdCache:
    return _build(FileIdCache, url)


def build_allowed(url: str | None) -> AllowedStorage:
    return _build(AllowedStorage, url)


def build_pending(url: str | None) -> PendingStorage:
    return _build(PendingStorage, url)


def build_restrict(url: str | None) -> RestrictStorage:
    return _build(RestrictStorage, url)


def build_clean(url: str | None) -> CleanStorage:
    return _build(CleanStorage, url)
