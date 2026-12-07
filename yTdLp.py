import asyncio
import os

import yt_dlp

from TrANs import normalize_case
from cAsh import ANIMATION, DEFAULT, VIDEO_NOTE


FORMAT_VOICE = "ba/b"
FORMAT_VIDEO_NOTE = "bv*+ba/b"
FORMAT_ANIMATION = "bv*/b"


def _build_name(info: dict, ext: str) -> str:
    uploader = normalize_case(info.get("uploader") or "")
    channel = normalize_case(info.get("channel") or "")
    title = normalize_case(info.get("title") or "")

    source = uploader or channel
    if source and title:
        base = f"{source} - {title}"
    elif source:
        base = source
    elif title:
        base = title
    else:
        base = info.get("id", "file")

    return f"{base}{ext}"


def _download(url: str, format_selector: str, output_dir: str) -> str:
    options = {
        "format": format_selector,
        "outtmpl": f"{output_dir}/%(id)s.%(ext)s",
        "quiet": True,
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        original = ydl.prepare_filename(info)

    ext = original[original.rfind("."):]
    new_name = _build_name(info, ext)
    new_path = os.path.join(output_dir, new_name)
    os.rename(original, new_path)
    return new_path


async def download(url: str, mode: str, output_dir: str) -> str:
    if mode == VIDEO_NOTE:
        format_selector = FORMAT_VIDEO_NOTE
    elif mode == ANIMATION:
        format_selector = FORMAT_ANIMATION
    elif mode == DEFAULT:
        format_selector = FORMAT_VIDEO_NOTE
    else:
        format_selector = FORMAT_VOICE
    return await asyncio.to_thread(
        _download, url, format_selector, output_dir
    )
