import os

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import FSInputFile, Message

from Reply import (
    BOT_KEYWORD,
    MEDIA_NAMES,
    MODE_COMMAND,
    MODE_PROMPT,
    ROTATING_REPLIES,
    TRIM_COMMANDS,
    TRIM_INVALID,
    TRIM_PROMPT,
)
from TrANs import (
    cleanup_chat_dir_if_empty,
    cleanup_process_dir,
    cleanup_user_dir_if_empty,
    get_process_dir,
    translate_text,
)
from bToN import build_mode_keyboard
from cAsh import (
    ANIMATION,
    DEFAULT,
    VIDEO_NOTE,
    VOICE,
    get_lang,
    get_mode,
    get_next_reply_index,
    get_trans_lang,
    is_admin,
)
from ediT import (
    TrimStates,
    download_telegram_media,
    parse_trim_range,
    trim_media,
)


router = Router()


MEDIA_TYPES = dict(
    zip(
        ("voice", "audio", "video", "video_note", "animation", "document"),
        MEDIA_NAMES,
    )
)

MEDIA_ATTRS = {
    "voice": "voice",
    "audio": "audio",
    "video": "video",
    "video_note": "video_note",
    "animation": "animation",
    "document": "document",
}


def _detect_media(message: Message) -> tuple[str, str] | None:
    for media_type, attr in MEDIA_ATTRS.items():
        media = getattr(message, attr, None)
        if media is not None:
            return media_type, media.file_id
    return None


def _is_trimable(message: Message) -> bool:
    if message.reply_to_message is None:
        return False
    return _detect_media(message.reply_to_message) is not None


async def _send_trimmed(message: Message, media_type: str, output: str) -> None:
    file = FSInputFile(output)
    if media_type == "voice":
        await message.answer_voice(file)
    elif media_type == "audio":
        await message.answer_audio(file)
    elif media_type == "video_note":
        await message.answer_video_note(file)
    elif media_type == "video":
        await message.answer_video(file)
    elif media_type == "animation":
        await message.answer_animation(file)
    else:
        await message.answer_document(file)


@router.message(F.text.in_(MODE_COMMAND))
async def handle_mode_command(message: Message, bot: Bot) -> None:
    chat_id = message.chat.id
    thread_id = message.message_thread_id
    user_id = message.from_user.id
    if chat_id < 0:
        admin = await is_admin(bot, chat_id, user_id)
        if not admin:
            lang_enabled = await get_lang(chat_id, thread_id, user_id)
            if lang_enabled:
                target = await get_trans_lang(chat_id, thread_id, user_id)
                translated = await translate_text(message.text, target)
                if translated is not None:
                    await message.reply(translated)
            return
    mode = await get_mode(chat_id, thread_id, user_id)
    lang = await get_lang(chat_id, thread_id, user_id)
    await message.answer(
        MODE_PROMPT,
        reply_markup=build_mode_keyboard(
            voice_active=mode == VOICE,
            video_note_active=mode == VIDEO_NOTE,
            animation_active=mode == ANIMATION,
            default_active=mode == DEFAULT,
            lang_active=lang,
        ),
    )


@router.message(F.text.in_(TRIM_COMMANDS), _is_trimable)
async def handle_trim_command(message: Message, state: FSMContext) -> None:
    detected = _detect_media(message.reply_to_message)
    media_type, file_id = detected
    prompt = await message.reply(TRIM_PROMPT)
    await state.set_state(TrimStates.waiting_range)
    await state.update_data(
        media_type=media_type,
        file_id=file_id,
        source_message_id=message.reply_to_message.message_id,
        prompt_message_id=prompt.message_id,
    )


@router.message(TrimStates.waiting_range)
async def handle_trim_range(
    message: Message, state: FSMContext, bot: Bot
) -> None:
    data = await state.get_data()
    media_type = data["media_type"]
    file_id = data["file_id"]
    source_message_id = data["source_message_id"]
    prompt_message_id = data["prompt_message_id"]
    parsed = parse_trim_range(message.text or "")
    await state.clear()
    if parsed is None:
        await bot.edit_message_text(
            TRIM_INVALID.format(MEDIA_TYPES[media_type]),
            chat_id=message.chat.id,
            message_id=prompt_message_id,
        )
        return
    start, end = parsed
    process_dir = get_process_dir(
        bot, message.chat.id, message.from_user.id, message.message_id
    )
    source, ext = await download_telegram_media(
        bot, file_id, process_dir, str(source_message_id)
    )
    output = os.path.join(process_dir, f"{message.message_id}{ext}")
    try:
        await trim_media(source, output, start, end)
        await _send_trimmed(message, media_type, output)
        await bot.delete_message(
            chat_id=message.chat.id, message_id=prompt_message_id
        )
    except Exception:
        pass
    finally:
        cleanup_process_dir(process_dir)
        cleanup_user_dir_if_empty(
            bot, message.chat.id, message.from_user.id
        )
        cleanup_chat_dir_if_empty(bot, message.chat.id)


@router.message(
    F.text,
    ~F.text.regexp(r"^https?://\S+$"),
    ~F.text.in_(MODE_COMMAND),
)
async def handle_rotating_reply(message: Message, bot: Bot) -> None:
    chat_id = message.chat.id
    thread_id = message.message_thread_id
    user_id = message.from_user.id
    text = message.text.strip()
    lang_enabled = await get_lang(chat_id, thread_id, user_id)

    if chat_id > 0:
        if lang_enabled:
            target = await get_trans_lang(chat_id, thread_id, user_id)
            translated = await translate_text(text, target)
            if translated is not None:
                await message.reply(translated)
                return
        index = await get_next_reply_index(chat_id, thread_id)
        reply = ROTATING_REPLIES[index % len(ROTATING_REPLIES)]
        await message.reply(reply)
        return

    if text == BOT_KEYWORD:
        index = await get_next_reply_index(chat_id, thread_id)
        reply = ROTATING_REPLIES[index % len(ROTATING_REPLIES)]
        await message.reply(reply)
        return

    if lang_enabled:
        target = await get_trans_lang(chat_id, thread_id, user_id)
        translated = await translate_text(text, target)
        if translated is not None:
            await message.reply(translated)
