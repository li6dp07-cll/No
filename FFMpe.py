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
    elif double_rot:
        filters.append("transpose=1,transpose=1,transpose=1")
    return filters


def _flip_filters(settings: dict) -> list[str]:
    if settings.get("flip_left") or settings.get("flip_right"):
        return ["hflip"]
    return []


def _ratio_filter(settings: dict, is_animation: bool) -> str | None:
    crop_ratio = settings.get("crop_ratio", "none")
    if crop_ratio == "none":
        return None
    try:
        ratio_w, ratio_h = map(int, crop_ratio.split(":"))
    except Exception:
        return None
    if ratio_w < ratio_h:
        return "crop='ih*{}/{}':'ih'".format(ratio_w, ratio_h)
    if not is_animation:
        return "crop='iw':'iw*{}/{}'".format(ratio_h, ratio_w)
    pos = settings.get("crop_pos", "center")
    out_h = "iw*{}/{}".format(ratio_h, ratio_w)
    if pos == "top":
        return "crop='iw':'{}':'0':'0'".format(out_h)
    if pos == "bottom":
        return "crop='iw':'{}':'0':'ih-{}'".format(out_h, out_h)
    return "crop='iw':'{}'".format(out_h)


def _optional_filters(settings: dict, is_animation: bool) -> list[str]:
    filters = _rotation_filters(settings)
    filters.extend(_flip_filters(settings))
    ratio = _ratio_filter(settings, is_animation)
    if ratio:
        filters.append(ratio)
    return filters


def _square_crop(settings: dict) -> str:
    size = "min(iw,ih)"
    pos = settings.get("crop_pos", "center")
    alt = settings.get("crop_alt", False)
    if pos == "top":
        if alt:
            x = "iw-{}".format(size)
            y = "floor((ih-{})/2)".format(size)
        else:
            x = "floor((iw-{})/2)".format(size)
            y = "0"
    elif pos == "bottom":
        if alt:
            x = "0"
            y = "floor((ih-{})/2)".format(size)
        else:
            x = "floor((iw-{})/2)".format(size)
            y = "ih-{}".format(size)
    else:
        return "crop='{}':'{}'".format(size, size)
    return "crop='{}':'{}':'{}':'{}'".format(size, size, x, y)


async def to_note_trim(in_path: str, out_path: str, start: str = "0", end: str | None = None, settings: dict | None = None) -> bool:
    args = ["-y", "-ss", start]
    if end:
        args.extend(["-to", end])
    settings = settings or {}
    filters = _optional_filters(settings, is_animation=False)
    filters.extend([
        _square_crop(settings),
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
    filters = _optional_filters(settings, is_animation=True)
    if filters:
        args.extend(["-vf", ",".join(filters)])
    args.extend(["-f", "mp4", out_path])
    return await _run_ffmpeg(*args)