import asyncio
import os

import yt_dlp

MAX_FILESIZE = 48 * 1024 * 1024


def _extract_entries(url: str) -> list[dict]:
    options = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "noplaylist": False,
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)
    if "entries" in info:
        return [entry for entry in info["entries"] if entry]
    return [info]


def _download(url: str, base: str, format_spec: str, progress_cb=None) -> tuple[dict, str]:
    options = {
        "format": format_spec,
        "outtmpl": base + ".%(ext)s",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "max_filesize": MAX_FILESIZE,
    }
    if progress_cb is not None:
        options["progress_hooks"] = [progress_cb]
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        path = ydl.prepare_filename(info)
        if os.path.exists(path) and os.path.getsize(path) > MAX_FILESIZE:
            raise RuntimeError(f"file too large: {os.path.getsize(path)}")
        return info, path


async def get_entries(url: str) -> list[dict]:
    return await asyncio.to_thread(_extract_entries, url)


async def download(url: str, base: str, progress_cb=None) -> tuple[dict, str]:
    return await asyncio.to_thread(_download, url, base, "b", progress_cb)


async def download_merge(url: str, base: str, progress_cb=None) -> tuple[dict, str]:
    return await asyncio.to_thread(_download, url, base, "bv+ba/b", progress_cb)
