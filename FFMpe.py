import asyncio


async def _run_ffmpeg(*args: str) -> bool:
    process = await asyncio.create_subprocess_exec(
        "ffmpeg",
        *args,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await process.wait()
    return process.returncode == 0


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


def _rotation_filters(settings: dict) -> list[str]:
    filters: list[str] = []
    double_rot = settings.get("double_rotate")
    if settings.get("landscape"):
        filters.append("transpose=1,transpose=1,transpose=1" if double_rot else "transpose=1")
    elif settings.get("portrait"):
        filters.append("transpose=2,transpose=2,transpose=2" if double_rot else "transpose=2")
    return filters


def _flip_filters(settings: dict) -> list[str]:
    if settings.get("flip_left") or settings.get("flip_right"):
        return ["hflip"]
    return []


def _ratio_filter(settings: dict) -> str | None:
    crop_ratio = settings.get("crop_ratio", "none")
    if crop_ratio == "none":
        return None
    try:
        ratio_w, ratio_h = map(int, crop_ratio.split(":"))
        if ratio_w < ratio_h:
            return f"crop='ih*{ratio_w}/{ratio_h}':'ih'"
        return f"crop='iw':'iw*{ratio_h}/{ratio_w}'"
    except Exception:
        return None


def _optional_filters(settings: dict) -> list[str]:
    filters = _rotation_filters(settings)
    filters.extend(_flip_filters(settings))
    ratio = _ratio_filter(settings)
    if ratio:
        filters.append(ratio)
    return filters


async def to_note_trim(in_path: str, out_path: str, start: str = "0", end: str | None = None, settings: dict | None = None) -> bool:
    args = ["-y", "-ss", start]
    if end:
        args.extend(["-to", end])
    filters = _optional_filters(settings or {})
    filters.extend([
        "crop='min(iw,ih)':'min(iw,ih)'",
        "scale=640:640",
        "setsar=1/1",
    ])
    args.extend([
        "-i", in_path,
        "-t", "60",
        "-vf", ",".join(filters),
        "-c:v", "libx264",
        "-f", "mp4",
        out_path,
    ])
    return await _run_ffmpeg(*args)


async def to_voice(in_path: str, out_path: str) -> bool:
    return await _run_ffmpeg(
        "-y", "-i", in_path, "-vn", "-c:a", "libopus", "-f", "ogg", out_path
    )


async def to_animation(in_path: str, out_path: str, settings: dict | None = None) -> bool:
    settings = settings or {}
    args = ["-y", "-i", in_path, "-an", "-c:v", "libx264"]
    filters = _optional_filters(settings)
    if filters:
        args.extend(["-vf", ",".join(filters)])
    args.extend(["-f", "mp4", out_path])
    return await _run_ffmpeg(*args)
