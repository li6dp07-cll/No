import os
import re
import shutil

from aiogram import Bot
from freetrans import Translator


BASE_DIR = "downloads"

LINK_PATTERN = re.compile(r"^https?://\S+$")
TELEGRAM_LINK_PATTERN = re.compile(
    r"^https?://(?:t\.me|telegram\.me|telegram\.dog)/", re.IGNORECASE
)
UPLOADER_CLEAN = re.compile(r"[^\w\s_]", re.UNICODE)
TITLE_CLEAN = re.compile(r"[^\w\s_&]", re.UNICODE)
MULTI_SPACE = re.compile(r"\s+", re.UNICODE)

UPPERCASE_CHARS = set("ATFGUJNMLБИА")


def is_supported_link(text: str) -> bool:
    if not LINK_PATTERN.match(text):
        return False
    if TELEGRAM_LINK_PATTERN.match(text):
        return False
    return True


def _clean(value: str, pattern: re.Pattern) -> str:
    cleaned = pattern.sub("", value)
    return MULTI_SPACE.sub(" ", cleaned).strip()


def _normalize_word(word: str) -> str:
    chars = []
    for ch in word:
        upper = ch.upper()
        if upper in UPPERCASE_CHARS:
            chars.append(upper)
        else:
            chars.append(ch.lower())
    if not chars:
        return ""
    if chars[-1] == "h":
        chars[-1] = "H"
    if (
        chars[0] == "s"
        and len(chars) > 1
        and chars[1] not in UPPERCASE_CHARS
        and chars[1].islower()
    ):
        chars[0] = "S"
    return "".join(chars)


def normalize_case(value: str) -> str:
    return " ".join(_normalize_word(word) for word in value.split(" "))


def _chat_parent(chat_id: int, bot_id: int) -> str:
    if chat_id > 0:
        return os.path.join(BASE_DIR, str(bot_id))
    return os.path.join(BASE_DIR, str(abs(chat_id)))


def get_process_dir(
    bot: Bot, chat_id: int, user_id: int, message_id: int
) -> str:
    parent = _chat_parent(chat_id, bot.id)
    process_dir = os.path.join(parent, str(user_id), str(message_id))
    os.makedirs(process_dir, exist_ok=True)
    return process_dir


def cleanup_process_dir(process_dir: str) -> None:
    shutil.rmtree(process_dir, ignore_errors=True)


def cleanup_user_dir_if_empty(
    bot: Bot, chat_id: int, user_id: int
) -> None:
    parent = _chat_parent(chat_id, bot.id)
    user_dir = os.path.join(parent, str(user_id))
    if os.path.isdir(user_dir) and not os.listdir(user_dir):
        os.rmdir(user_dir)


def cleanup_chat_dir_if_empty(bot: Bot, chat_id: int) -> None:
    if chat_id > 0:
        return
    chat_dir = os.path.join(BASE_DIR, str(abs(chat_id)))
    if os.path.isdir(chat_dir) and not os.listdir(chat_dir):
        shutil.rmtree(chat_dir, ignore_errors=True)


async def translate_text(text: str, lang: str) -> str | None:
    try:
        async with Translator() as translator:
            result = await translator.translate(text, dest=lang)
            return normalize_case(result.text)
    except Exception:
        return None
