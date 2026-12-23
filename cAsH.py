import json

from cAsH_Two import (
    CACHE_PREFIX,
    FILE_ID_TTL,
    FlagStorage,
    StorageBase,
    _build,
    _hash_key,
)

VALID_ADMIN_MEDIA_KINDS = (
    "sticker",
    "animation",
    "video_note",
    "voice",
    "video",
    "photo",
    "custom_emoji",
)

VALID_BOT_MSG_KINDS = (
    "text",
    "sticker",
    "animation",
    "video_note",
    "voice",
    "audio",
    "document",
    "video",
    "photo",
)


class FileIdCache(StorageBase):
    @staticmethod
    def _signature(mode: str, settings: dict | None) -> str:
        if mode in ("animation", "note", "default") and settings:
            return (
                f"{mode}:"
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

    async def get(
        self, url: str, mode: str, settings: dict | None = None
    ) -> str | None:
        return await self._get(self.key(url, mode, settings))

    async def set(
        self, url: str, mode: str, file_id: str, settings: dict | None = None
    ) -> None:
        await self._set(self.key(url, mode, settings), file_id, ttl=FILE_ID_TTL)

    async def delete(
        self, url: str, mode: str, settings: dict | None = None
    ) -> None:
        await self._del(self.key(url, mode, settings))

    @staticmethod
    def source_key(
        source_file_id: str, action: str, detail: str, signature: str
    ) -> str:
        return CACHE_PREFIX + "src_id:" + _hash_key(
            f"{source_file_id}|{action}|{detail}|{signature}"
        )

    @staticmethod
    def _source_key_for(
        source_file_id: str,
        action: str,
        detail: str,
        settings: dict | None,
        mode: str,
    ) -> str:
        sig = FileIdCache._signature(mode, settings) if mode else "plain"
        return FileIdCache.source_key(source_file_id, action, detail, sig)

    async def get_by_source(
        self,
        source_file_id: str,
        action: str,
        detail: str,
        settings: dict | None = None,
        mode: str = "",
    ) -> str | None:
        return await self._get(
            self._source_key_for(source_file_id, action, detail, settings, mode)
        )

    async def set_by_source(
        self,
        source_file_id: str,
        action: str,
        detail: str,
        file_id: str,
        settings: dict | None = None,
        mode: str = "",
    ) -> None:
        await self._set(
            self._source_key_for(source_file_id, action, detail, settings, mode),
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
        await self._del(
            self._source_key_for(source_file_id, action, detail, settings, mode)
        )


class PendingStorage(StorageBase):
    async def recently_notified(self, target_id: int) -> bool:
        return await self._get(CACHE_PREFIX + f"pending:{target_id}") is not None

    async def mark(self, target_id: int) -> None:
        await self._set(CACHE_PREFIX + f"pending:{target_id}", "1", ttl=6 * 60 * 60)


class RestrictStorage(FlagStorage):
    prefix = "restrict"

    async def is_restricted(self, mode_key: str) -> bool:
        return await self._get_flag(mode_key)

    async def set_restricted(self, mode_key: str, active: bool) -> None:
        await self._set_flag(mode_key, active)


class CleanStorage(FlagStorage):
    prefix = "clean"

    async def is_clean(self, mode_key: str) -> bool:
        return await self._get_flag(mode_key)

    async def set_clean(self, mode_key: str, active: bool) -> None:
        await self._set_flag(mode_key, active)


class ModeStorage(StorageBase):
    async def get(self, mode_key: str) -> str:
        return await self._get(CACHE_PREFIX + f"mode:{mode_key}") or "voice"

    async def set(self, mode_key: str, mode: str) -> None:
        await self._set(CACHE_PREFIX + f"mode:{mode_key}", mode)

    async def get_previous(self, mode_key: str) -> str | None:
        return await self._get(CACHE_PREFIX + f"prev_mode:{mode_key}")

    async def set_previous(self, mode_key: str, mode: str) -> None:
        await self._set(CACHE_PREFIX + f"prev_mode:{mode_key}", mode)










def build_file_cache(url: str | None) -> FileIdCache:
    return _build(FileIdCache, url)


def build_pending(url: str | None) -> PendingStorage:
    return _build(PendingStorage, url)


def build_restrict(url: str | None) -> RestrictStorage:
    return _build(RestrictStorage, url)


def build_clean(url: str | None) -> CleanStorage:
    return _build(CleanStorage, url)




def build_modes(url: str | None) -> ModeStorage:
    return _build(ModeStorage, url)






