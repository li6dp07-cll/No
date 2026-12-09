from cAsh import CACHE_PREFIX, FILE_ID_TTL, RedisBase, _build, _hash_key


def _encode_flags(settings: dict) -> str:
    return ",".join([
        "1" if settings["enabled"] else "0",
        "1" if settings["landscape"] else "0",
        "1" if settings["portrait"] else "0",
        "1" if settings["flip_left"] else "0",
        "1" if settings["flip_right"] else "0",
        "1" if settings.get("double_rotate") else "0",
        settings.get("crop_ratio", "none"),
        settings.get("crop_type", "none"),
    ])


def _decode_flags(value: str) -> dict:
    parts = value.split(",")
    if len(parts) == 6:
        return {
            "enabled": parts[0] == "1",
            "landscape": parts[1] == "1",
            "portrait": parts[2] == "1",
            "flip_left": parts[3] == "1",
            "flip_right": parts[4] == "1",
            "double_rotate": False,
            "crop_ratio": parts[5] if parts[5] != "none" else "none",
            "crop_type": "none",
        }
    if len(parts) == 7:
        return {
            "enabled": parts[0] == "1",
            "landscape": parts[1] == "1",
            "portrait": parts[2] == "1",
            "flip_left": parts[3] == "1",
            "flip_right": parts[4] == "1",
            "double_rotate": False,
            "crop_ratio": parts[5] if parts[5] != "none" else "none",
            "crop_type": parts[6] if parts[6] != "none" else "none",
        }
    return {
        "enabled": parts[0] == "1",
        "landscape": parts[1] == "1",
        "portrait": parts[2] == "1",
        "flip_left": parts[3] == "1",
        "flip_right": parts[4] == "1",
        "double_rotate": parts[5] == "1" if len(parts) > 5 else False,
        "crop_ratio": parts[6] if len(parts) > 6 and parts[6] != "none" else "none",
        "crop_type": parts[7] if len(parts) > 7 and parts[7] != "none" else "none",
    }


def _default_flags() -> dict:
    return {
        "enabled": False,
        "landscape": False,
        "portrait": False,
        "flip_left": False,
        "flip_right": False,
        "double_rotate": False,
        "crop_ratio": "none",
        "crop_type": "none",
    }


class AnimationSettings(RedisBase):
    async def get(self, mode_key: str) -> dict:
        value = await self._get(CACHE_PREFIX + f"animation:{mode_key}")
        return _decode_flags(value) if value else _default_flags()

    async def set(self, mode_key: str, settings: dict) -> None:
        await self._set(CACHE_PREFIX + f"animation:{mode_key}", _encode_flags(settings))


class NoteSettings(RedisBase):
    async def get(self, mode_key: str) -> dict:
        value = await self._get(CACHE_PREFIX + f"note:{mode_key}")
        return _decode_flags(value) if value else _default_flags()

    async def set(self, mode_key: str, settings: dict) -> None:
        await self._set(CACHE_PREFIX + f"note:{mode_key}", _encode_flags(settings))


class DefaultSettings(RedisBase):
    async def get(self, mode_key: str) -> dict:
        value = await self._get(CACHE_PREFIX + f"default:{mode_key}")
        if not value:
            return {"enabled": False, "send_as": "document"}
        parts = value.split(",")
        return {
            "enabled": parts[0] == "1",
            "send_as": parts[1] if len(parts) > 1 and parts[1] in ("document", "video") else "document",
        }

    async def set(self, mode_key: str, settings: dict) -> None:
        value = ",".join([
            "1" if settings["enabled"] else "0",
            "video" if settings.get("send_as") == "video" else "document",
        ])
        await self._set(CACHE_PREFIX + f"default:{mode_key}", value)


class FileIdCache(RedisBase):
    @staticmethod
    def _signature(mode: str, settings: dict | None) -> str:
        if mode in ("animation", "note") and settings:
            parts = [
                "1" if settings.get(key) else "0"
                for key in ("landscape", "portrait", "flip_left", "flip_right", "double_rotate")
            ]
            parts.append(settings.get("crop_ratio", "none"))
            parts.append(settings.get("crop_type", "none"))
            return f"{mode}:{'_'.join(parts)}"
        if mode == "default" and settings:
            return f"default:{settings.get('send_as', 'document')}"
        return mode

    @staticmethod
    def key(url: str, mode: str, settings: dict | None = None) -> str:
        return CACHE_PREFIX + "file_id:" + _hash_key(f"{url}|{FileIdCache._signature(mode, settings)}")

    async def get(self, url: str, mode: str, settings: dict | None = None) -> str | None:
        return await self._get(self.key(url, mode, settings))

    async def set(self, url: str, mode: str, file_id: str, settings: dict | None = None) -> None:
        await self._set(self.key(url, mode, settings), file_id, ttl=FILE_ID_TTL)

    async def delete(self, url: str, mode: str, settings: dict | None = None) -> None:
        await self._del(self.key(url, mode, settings))

    @staticmethod
    def source_key(source_file_id: str, action: str, detail: str) -> str:
        return CACHE_PREFIX + "src_id:" + _hash_key(f"{source_file_id}|{action}|{detail}")

    async def get_by_source(self, source_file_id: str, action: str, detail: str) -> str | None:
        return await self._get(self.source_key(source_file_id, action, detail))

    async def set_by_source(self, source_file_id: str, action: str, detail: str, file_id: str) -> None:
        await self._set(self.source_key(source_file_id, action, detail), file_id, ttl=FILE_ID_TTL)

    async def delete_by_source(self, source_file_id: str, action: str, detail: str) -> None:
        await self._del(self.source_key(source_file_id, action, detail))


def build_animation(url: str | None) -> AnimationSettings:
    return _build(AnimationSettings, url)


def build_note(url: str | None) -> NoteSettings:
    return _build(NoteSettings, url)


def build_default(url: str | None) -> DefaultSettings:
    return _build(DefaultSettings, url)


def build_file_cache(url: str | None) -> FileIdCache:
    return _build(FileIdCache, url)
