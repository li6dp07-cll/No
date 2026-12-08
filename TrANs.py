import asyncio
import logging
import os
import re

from freetrans import Translator

log = logging.getLogger("voicebot")
BASE_DIR = "downloads"
UPPER_TARGETS = set("ATFGUJNMLБИА")


def _root(chat_id: int, bot_id: int, is_private: bool) -> str:
    return str(bot_id) if is_private else str(chat_id).removeprefix("-")


def user_dir(chat_id: int, user_id: int, bot_id: int, is_private: bool, temp_id: int) -> str:
    path = os.path.join(BASE_DIR, _root(chat_id, bot_id, is_private), str(user_id), str(temp_id))
    os.makedirs(path, exist_ok=True)
    return path


def _try_rmdir(path: str) -> None:
    try:
        os.rmdir(path)
    except OSError:
        pass


def cleanup(chat_id: int, user_id: int, bot_id: int, is_private: bool, temp_id: int) -> None:
    root = _root(chat_id, bot_id, is_private)
    process_path = os.path.join(BASE_DIR, root, str(user_id), str(temp_id))
    user_path = os.path.join(BASE_DIR, root, str(user_id))
    root_path = os.path.join(BASE_DIR, root)

    if os.path.isdir(process_path):
        for filename in os.listdir(process_path):
            try:
                os.remove(os.path.join(process_path, filename))
            except OSError:
                pass

    _try_rmdir(process_path)
    _try_rmdir(user_path)
    _try_rmdir(root_path)
    _try_rmdir(BASE_DIR)


def has_formatting_chars(text: str) -> bool:
    lowered = text.lower()
    return any(char.upper() in UPPER_TARGETS for char in text) or "ss" in lowered or "h" in lowered


def fix_format(text: str) -> str:
    result: list[str] = []
    previous = ""
    length = len(text)

    for index, char in enumerate(text):
        is_word_end = (index == length - 1) or not text[index + 1].isalnum()
        lowered = char.lower()

        if lowered == "s":
            result.append("S" if previous == "s" else "s")
        elif char == "h" and is_word_end:
            result.append("H")
        elif lowered == "d" and is_word_end:
            if len(result) >= 2 and result[-1].islower() and result[-2].islower():
                result.append("D")
            else:
                result.append(char)
        elif char.upper() in UPPER_TARGETS:
            result.append(char.upper())
        elif "a" <= lowered <= "z" or "а" <= lowered <= "я":
            result.append(lowered)
        else:
            result.append(char)

        if result:
            previous = result[-1]

    return "".join(result)


def _clean_name_part(value: str) -> str:
    return fix_format(re.sub(r"[^\w]", "", re.sub(r"\s+", "_", value.strip())))


def _clean_title_part(value: str) -> str:
    cleaned = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", value.strip()).replace("_", "")).strip()
    return fix_format(cleaned)


def make_name(info: dict, fallback: str) -> str:
    publisher = _clean_name_part(info.get("uploader") or "")
    channel_name = _clean_name_part(info.get("channel") or "")
    title_clean = _clean_title_part(info.get("title") or "")

    if publisher and title_clean:
        name = f"{publisher} - {title_clean}"
    elif channel_name and title_clean:
        name = f"{channel_name} - {title_clean}"
    elif title_clean:
        name = title_clean
    elif publisher:
        name = publisher
    elif channel_name:
        name = channel_name
    else:
        name = fallback

    return name[:120].rstrip() or fallback


def _translate_sync(text: str, dest: str) -> str:
    return Translator().translate(text, dest=dest)


async def process_translation(text: str, dest: str) -> str | None:
    try:
        translated = await asyncio.to_thread(_translate_sync, text, dest)
        translated = translated.text if hasattr(translated, "text") else translated
        return fix_format(translated.replace(".", "").strip())
    except Exception as exc:
        log.warning("translation failed: %s", exc)
        return None
