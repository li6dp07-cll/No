import asyncio
import os

from yTdLp import MAX_FILESIZE, MAX_NOTE_FILESIZE


async def _run_ffmpeg(*args: str) -> bool:
    process = await asyncio.create_subprocess_exec(
        "ffmpeg",
        *args,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await process.wait()
    return process.returncode == 0


def _out_path(base: str, in_path: str, forced_ext: str | None = None) -> str:
    if forced_ext:
        return base + forced_ext
    return base + os.path.splitext(in_path)[1]


async def _trim(in_path: str, out_path: str, start: str, end: str | None = None) -> bool:
    args = ["-y", "-ss", start]
    if end:
        args.extend(["-to", end])
    args.extend(["-i", in_path, "-c", "copy", out_path])
    return await _run_ffmpeg(*args)


async def trim_voice(in_path: str, out_path: str, start: str, end: str | None = None) -> bool:
    return await _trim(in_path, out_path, start, end)


async def trim_video(in_path: str, out_path: str, start: str, end: str | None = None) -> bool:
    return await _trim(in_path, out_path, start, end)


async def to_note_trim(in_path: str, out_path: str, start: str = "0", end: str | None = None) -> bool:
    args = ["-y", "-ss", start]
    if end:
        args.extend(["-to", end])
    args.extend([
        "-i", in_path,
        "-t", "60",
        "-vf", "crop='min(iw,ih)':'min(iw,ih)',scale=640:640,setsar=1/1",
        "-c:v", "libx264",
        "-f", "mp4",
        out_path,
    ])
    return await _run_ffmpeg(*args)


async def to_voice(in_path: str, out_path: str) -> bool:
    return await _run_ffmpeg(
        "-y", "-i", in_path, "-vn", "-c:a", "libopus", "-f", "ogg", out_path
    )


def _sticker_filters(settings: dict) -> list[str]:
    filters: list[str] = []
    double_rot = settings.get("double_rotate")
    if settings.get("landscape"):
        filters.append("transpose=1,transpose=1,transpose=1" if double_rot else "transpose=1")
    elif settings.get("portrait"):
        filters.append("transpose=2,transpose=2,transpose=2" if double_rot else "transpose=2")

    crop_ratio = settings.get("crop_ratio", "none")
    if crop_ratio != "none":
        try:
            ratio_w, ratio_h = map(int, crop_ratio.split(":"))
            if ratio_w < ratio_h:
                filters.append(f"crop='ih*{ratio_w}/{ratio_h}':'ih'")
            else:
                filters.append(f"crop='iw':'iw*{ratio_h}/{ratio_w}'")
        except Exception:
            pass

    if settings.get("flip_left") or settings.get("flip_right"):
        filters.append("hflip")

    return filters


async def to_sticker(in_path: str, out_path: str, settings: dict | None = None) -> bool:
    settings = settings or {}
    args = ["-y", "-i", in_path, "-an", "-c:v", "libx264"]
    filters = _sticker_filters(settings)
    if filters:
        args.extend(["-vf", ",".join(filters)])
    args.extend(["-f", "mp4", out_path])
    return await _run_ffmpeg(*args)
