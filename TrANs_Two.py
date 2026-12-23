import re

from TrANs_cV import fix_format


def _clean_name_part(value: str) -> str:
    return fix_format(re.sub(r"[^\w]", "", re.sub(r"\s+", "_", value.strip())))


def _clean_title_part(value: str) -> str:
    cleaned = re.sub(
        r"\s+", " ", re.sub(r"[^\w\s]", "", value.strip()).replace("_", "")
    ).strip()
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
    return name.rstrip() or fallback
