import re
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from shutil import rmtree

DOWNLOAD = Path("DOWNLOAD")
BLOCKED_URL = r"^https?://t\.me/\S+$"
UPPER_SET = set("ATFGUJNMLБИА")


@asynccontextmanager
async def user_directory(user_id, job_id):
    user = DOWNLOAD / str(user_id)
    path = user / str(job_id)
    path.mkdir(parents=True, exist_ok=True)
    try:
        yield path
    finally:
        with suppress(OSError):
            rmtree(path, ignore_errors=True)
        with suppress(OSError):
            user.rmdir()


def adjust_case(text):
    return "".join(c.upper() if c in UPPER_SET else c.lower() for c in text)


def clean_name(text, title=False):
    allowed = r"[^\w\s&]" if title else r"[^\w\s]"
    cleaned = re.sub(allowed, "", text)
    return " ".join(cleaned.split())


def cache_key(url, mode, fmt, ratio, mute):
    parts = [url, mode, ",".join(sorted(fmt)), ratio, str(mute)]
    return "cache:" + ":".join(parts)
