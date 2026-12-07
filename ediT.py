import asyncio
import os
import re

from aiogram import Bot
from aiogram.fsm.state import State, StatesGroup


class TrimStates(StatesGroup):
    waiting_range = State()


SEPARATORS = re.compile(r"\s+(?:/|-)\s+|\s+")
TIME_PATTERN = re.compile(r"^\d{1,2}(?::\d{1,2}){0,2}$")


def _parse_time(value: str) -> int | None:
    if not TIME_PATTERN.match(value):
        return None
    parts = [int(part) for part in value.split(":")]
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def parse_trim_range(text: str) -> tuple[int, int | None] | None:
    parts = [part for part in SEPARATORS.split(text.strip()) if part]
    if len(parts) == 1:
        start = _parse_time(parts[0])
        return (start, None) if start is not None else None
    if len(parts) == 2:
        start = _parse_time(parts[0])
        end = _parse_time(parts[1])
        if start is None or end is None or start >= end:
            return None
        return (start, end)
    return None


async def trim_media(
    input_path: str,
    output_path: str,
    start: int,
    end: int | None,
) -> None:
    args = ["ffmpeg", "-i", input_path, "-ss", str(start)]
    if end is not None:
        args += ["-t", str(end - start)]
    args += ["-c", "copy", "-y", output_path]
    process = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await process.communicate()


async def download_telegram_media(
    bot: Bot, file_id: str, destination_dir: str, base_name: str
) -> tuple[str, str]:
    file = await bot.get_file(file_id)
    ext = os.path.splitext(file.file_path)[1]
    destination = os.path.join(destination_dir, f"{base_name}{ext}")
    await bot.download_file(file.file_path, destination)
    return destination, ext
