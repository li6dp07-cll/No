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


async def _trim(
    in_path: str, out_path: str, start: str, end: str | None = None
) -> bool:
    args = ["-y", "-ss", start]
    if end:
        args.extend(["-to", end])
    args.extend(["-i", in_path, "-c", "copy", out_path])
    return await _run_ffmpeg(*args)


async def _trim_with_opts(
    in_path: str,
    out_path: str,
    start: str,
    end: str | None,
    *extra_args: str,
) -> bool:
    args = ["-y", "-i", in_path, "-ss", start]
    if end:
        args.extend(["-to", end])
    args.extend([*extra_args, out_path])
    return await _run_ffmpeg(*args)


async def _trim_reencode(
    in_path: str, out_path: str, start: str, end: str | None = None
) -> bool:
    return await _trim_with_opts(
        in_path, out_path, start, end, "-c:v", "libx264"
    )


async def _trim_voice_reencode(
    in_path: str, out_path: str, start: str, end: str | None = None
) -> bool:
    return await _trim_with_opts(
        in_path, out_path, start, end, "-c:a", "libopus"
    )


def _rotation_filters(settings: dict) -> list[str]:
    double_rot = settings.get("double_rotate")
    for flag, code in (("landscape", "transpose=1"), ("portrait", "transpose=2")):
        if settings.get(flag):
            return [",".join([code] * (3 if double_rot else 1))]
    if double_rot:
        count = 4 if settings.get("flip_left") else 3
        return [",".join(["transpose=2"] * count)]
    return []


def _flip_filters(settings: dict) -> list[str]:
    return ["hflip"] if settings.get("flip_left") else []


def _ratio_filter(settings: dict, is_animation: bool) -> str | None:
    crop_ratio = settings.get("crop_ratio", "none")
    if crop_ratio == "none":
        return None
    try:
        ratio_w, ratio_h = map(int, crop_ratio.split(":"))
    except Exception:
        return None
    out_w = rf"min(iw\,ih*{ratio_w}/{ratio_h})"
    out_h = rf"min(ih\,iw*{ratio_h}/{ratio_w})"
    if ratio_w < ratio_h or not is_animation:
        return f"crop='{out_w}':'{out_h}'"
    pos = settings.get("crop_pos", "center")
    if pos == "top":
        return f"crop='{out_w}':'{out_h}':'(iw-{out_w})/2':'0'"
    if pos == "bottom":
        return f"crop='{out_w}':'{out_h}':'(iw-{out_w})/2':'ih-{out_h}'"
    return f"crop='{out_w}':'{out_h}'"


def _optional_filters(settings: dict, is_animation: bool) -> list[str]:
    filters = _rotation_filters(settings)
    filters.extend(_flip_filters(settings))
    ratio = _ratio_filter(settings, is_animation)
    if ratio:
        filters.append(ratio)
    return filters


def _square_crop(settings: dict) -> str:
    size = r"min(iw\,ih)"
    pos = settings.get("crop_pos", "center")
    alt = settings.get("crop_alt", False)
    if pos == "top":
        x = f"iw-{size}" if alt else f"(iw-{size})/2"
        y = f"(ih-{size})/2" if alt else "0"
    elif pos == "bottom":
        x = "0" if alt else f"(iw-{size})/2"
        y = f"(ih-{size})/2" if alt else f"ih-{size}"
    else:
        return f"crop='{size}':'{size}'"
    return f"crop='{size}':'{size}':'{x}':'{y}'"


async def to_note_trim(
    in_path: str,
    out_path: str,
    start: str = "0",
    end: str | None = None,
    settings: dict | None = None,
) -> bool:
    args = ["-y", "-ss", start]
    if end:
        args.extend(["-to", end])
    settings = settings or {}
    filters = _optional_filters(settings, is_animation=False)
    filters.extend([_square_crop(settings), "scale=640:640", "setsar=1/1"])
    args.extend(
        [
            "-i",
            in_path,
            "-t",
            "60",
            "-vf",
            ",".join(filters),
        ]
    )
    if settings.get("mute_audio"):
        args.append("-an")
    args.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_path])
    return await _run_ffmpeg(*args)


async def to_voice(in_path: str, out_path: str) -> bool:
    return await _run_ffmpeg(
        "-y", "-i", in_path, "-vn", "-c:a", "libopus", out_path
    )


async def to_animation(
    in_path: str, out_path: str, settings: dict | None = None
) -> bool:
    settings = settings or {}
    filters = _optional_filters(settings, is_animation=True)
    filters.append("scale=trunc(iw/2)*2:trunc(ih/2)*2")
    args = [
        "-y",
        "-i",
        in_path,
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-vf",
        ",".join(filters),
        out_path,
    ]
    return await _run_ffmpeg(*args)


async def merge_audio_to_note(
    video_path: str,
    audio_path: str,
    out_path: str,
    duration: float | None = None,
    shortest: bool = False,
) -> bool:
    args = ["-y", "-i", video_path, "-i", audio_path]
    if duration:
        args.extend(["-t", str(duration)])
    args.extend(
        [
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "libx264",
        ]
    )
    if shortest:
        args.append("-shortest")
    args.append(out_path)
    return await _run_ffmpeg(*args)
