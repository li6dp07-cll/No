from Reply import (
    MEDIA_ANIMATION,
    MEDIA_AUDIO,
    MEDIA_AUDIO_FILE,
    MEDIA_DOC,
    MEDIA_NOTE,
    MEDIA_VIDEO,
    MODE_ANIMATION,
    MODE_NOTE,
    MODE_VOICE,
)

_SOURCE_NAMES = {
    "animation": MEDIA_ANIMATION,
    "video": MEDIA_VIDEO,
    "video_note": MEDIA_NOTE,
    "document": MEDIA_DOC,
    "audio": MEDIA_AUDIO_FILE,
    "voice": MEDIA_AUDIO,
}

_TARGET_NAMES = {
    MODE_NOTE: MODE_NOTE,
    MODE_ANIMATION: MODE_ANIMATION,
    MODE_VOICE: MODE_VOICE,
}

_MODE_NAMES = {
    MODE_VOICE: "voice",
    MODE_NOTE: "note",
    MODE_ANIMATION: "animation",
}


def _source_name(reply) -> str:
    for attr, name in _SOURCE_NAMES.items():
        if getattr(reply, attr, None):
            return name
    return MEDIA_AUDIO
