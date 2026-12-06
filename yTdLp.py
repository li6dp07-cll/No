from yt_dlp import YoutubeDL

from Reply import ANIM, DEFAULT, VNOTE, VOICE

VIDEO_FORMAT = "bv*+ba/b"
FORMATS = {
    VOICE: "ba/b",
    DEFAULT: VIDEO_FORMAT,
    VNOTE: VIDEO_FORMAT,
    ANIM: "bv*/b",
}


def fetch_media(url, mode, folder):
    opts = {
        "format": FORMATS[mode],
        "outtmpl": f"{folder}/%(id)s.%(ext)s",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "match_filter": "!is_live & !is_upcoming & !post_live",
    }
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url)
        path = info["requested_downloads"][0]["filepath"]
        name = info.get("uploader") or info.get("channel") or ""
        return path, name, info.get("title", ""), info.get("id", "")
