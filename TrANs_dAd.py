import logging

from freetrans import Translator

from TrANs_cV import fix_format

log = logging.getLogger("voicebot")


async def process_translation(text: str, dest: str) -> str | None:
    try:
        async with Translator() as translator:
            result = await translator.translate(text, dest=dest)
            translated = result.text if hasattr(result, "text") else result
            return fix_format(translated.replace(".", "").strip())
    except Exception as exc:
        log.warning("translation failed: %s", exc)
        return None
