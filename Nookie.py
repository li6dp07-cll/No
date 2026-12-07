import os
import random

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, FSInputFile, Message

from Reply import (
    DOWNLOAD_FAILED,
    DOWNLOAD_FAILED_WORDS,
    DOWNLOAD_START,
)
from TrANs import (
    cleanup_chat_dir_if_empty,
    cleanup_process_dir,
    cleanup_user_dir_if_empty,
    get_process_dir,
    is_supported_link,
)
from bToN import (
    ACTIVATE,
    ANIMATION_ACTIVATE,
    ANIMATION_DEACTIVATE,
    BACK,
    DEACTIVATE,
    DEFAULT_ACTIVATE,
    DEFAULT_DEACTIVATE,
    ENG,
    LANG,
    LANG_ACTIVATE,
    LANG_DEACTIVATE,
    RUS,
    build_animation_submenu,
    build_default_submenu,
    build_lang_submenu,
    build_mode_keyboard,
    build_video_note_submenu,
)
from cAsh import (
    ANIMATION,
    DEFAULT,
    TRANS_EN,
    TRANS_RU,
    VIDEO_NOTE,
    VOICE,
    get_lang,
    get_mode,
    get_prev_mode,
    get_trans_lang,
    set_lang,
    set_mode,
    set_trans_lang,
)
from FFMpe import (
    VIDEO_EXTENSION,
    VOICE_EXTENSION,
    to_animation,
    to_voice,
    to_video_note,
)
from yTdLp import download


router = Router()


async def _toggle_mode(
    query: CallbackQuery, target: str, fallback: str
) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    current = await get_mode(chat_id, thread_id, user_id)
    if current == target:
        prev = await get_prev_mode(chat_id, thread_id, user_id)
        new_mode = prev if prev is not None else fallback
        await set_mode(chat_id, thread_id, user_id, new_mode)
    else:
        await set_mode(chat_id, thread_id, user_id, target)
    mode = await get_mode(chat_id, thread_id, user_id)
    lang = await get_lang(chat_id, thread_id, user_id)
    await query.message.edit_reply_markup(
        reply_markup=build_mode_keyboard(
            voice_active=mode == VOICE,
            video_note_active=mode == VIDEO_NOTE,
            animation_active=mode == ANIMATION,
            default_active=mode == DEFAULT,
            lang_active=lang,
        )
    )
    await query.answer()


@router.callback_query(F.data == VOICE)
async def handle_voice_button(query: CallbackQuery) -> None:
    await _toggle_mode(query, VOICE, ANIMATION)


@router.callback_query(F.data == VIDEO_NOTE)
async def handle_video_note_button(query: CallbackQuery) -> None:
    mode = await get_mode(
        query.message.chat.id,
        query.message.message_thread_id,
        query.from_user.id,
    )
    enabled = mode == VIDEO_NOTE
    await query.message.edit_reply_markup(
        reply_markup=build_video_note_submenu(enabled)
    )
    await query.answer()


@router.callback_query(F.data == ANIMATION)
async def handle_animation_button(query: CallbackQuery) -> None:
    mode = await get_mode(
        query.message.chat.id,
        query.message.message_thread_id,
        query.from_user.id,
    )
    enabled = mode == ANIMATION
    await query.message.edit_reply_markup(
        reply_markup=build_animation_submenu(enabled)
    )
    await query.answer()


@router.callback_query(F.data == DEFAULT)
async def handle_default_button(query: CallbackQuery) -> None:
    mode = await get_mode(
        query.message.chat.id,
        query.message.message_thread_id,
        query.from_user.id,
    )
    enabled = mode == DEFAULT
    await query.message.edit_reply_markup(
        reply_markup=build_default_submenu(enabled)
    )
    await query.answer()


@router.callback_query(F.data == LANG)
async def handle_lang_button(query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    enabled = await get_lang(chat_id, thread_id, user_id)
    lang = await get_trans_lang(chat_id, thread_id, user_id)
    await query.message.edit_reply_markup(
        reply_markup=build_lang_submenu(enabled, lang)
    )
    await query.answer()


@router.callback_query(F.data == ACTIVATE)
async def handle_activate(query: CallbackQuery) -> None:
    await set_mode(
        query.message.chat.id,
        query.message.message_thread_id,
        query.from_user.id,
        VIDEO_NOTE,
    )
    await query.message.edit_reply_markup(
        reply_markup=build_video_note_submenu(True)
    )
    await query.answer()


@router.callback_query(F.data == DEACTIVATE)
async def handle_deactivate(query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    prev = await get_prev_mode(chat_id, thread_id, user_id)
    new_mode = prev if prev is not None else VOICE
    await set_mode(chat_id, thread_id, user_id, new_mode)
    await query.message.edit_reply_markup(
        reply_markup=build_video_note_submenu(False)
    )
    await query.answer()


@router.callback_query(F.data == ANIMATION_ACTIVATE)
async def handle_animation_activate(query: CallbackQuery) -> None:
    await set_mode(
        query.message.chat.id,
        query.message.message_thread_id,
        query.from_user.id,
        ANIMATION,
    )
    await query.message.edit_reply_markup(
        reply_markup=build_animation_submenu(True)
    )
    await query.answer()


@router.callback_query(F.data == ANIMATION_DEACTIVATE)
async def handle_animation_deactivate(query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    prev = await get_prev_mode(chat_id, thread_id, user_id)
    new_mode = prev if prev is not None else VIDEO_NOTE
    await set_mode(chat_id, thread_id, user_id, new_mode)
    await query.message.edit_reply_markup(
        reply_markup=build_animation_submenu(False)
    )
    await query.answer()


@router.callback_query(F.data == DEFAULT_ACTIVATE)
async def handle_default_activate(query: CallbackQuery) -> None:
    await set_mode(
        query.message.chat.id,
        query.message.message_thread_id,
        query.from_user.id,
        DEFAULT,
    )
    await query.message.edit_reply_markup(
        reply_markup=build_default_submenu(True)
    )
    await query.answer()


@router.callback_query(F.data == DEFAULT_DEACTIVATE)
async def handle_default_deactivate(query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    prev = await get_prev_mode(chat_id, thread_id, user_id)
    new_mode = prev if prev is not None else VOICE
    await set_mode(chat_id, thread_id, user_id, new_mode)
    await query.message.edit_reply_markup(
        reply_markup=build_default_submenu(False)
    )
    await query.answer()


@router.callback_query(F.data == LANG_ACTIVATE)
async def handle_lang_activate(query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    await set_lang(chat_id, thread_id, user_id, True)
    lang = await get_trans_lang(chat_id, thread_id, user_id)
    await query.message.edit_reply_markup(
        reply_markup=build_lang_submenu(True, lang)
    )
    await query.answer()


@router.callback_query(F.data == LANG_DEACTIVATE)
async def handle_lang_deactivate(query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    await set_lang(chat_id, thread_id, user_id, False)
    lang = await get_trans_lang(chat_id, thread_id, user_id)
    await query.message.edit_reply_markup(
        reply_markup=build_lang_submenu(False, lang)
    )
    await query.answer()


@router.callback_query(F.data == RUS)
async def handle_rus_button(query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    await set_trans_lang(chat_id, thread_id, user_id, TRANS_RU)
    enabled = await get_lang(chat_id, thread_id, user_id)
    await query.message.edit_reply_markup(
        reply_markup=build_lang_submenu(enabled, TRANS_RU)
    )
    await query.answer()


@router.callback_query(F.data == ENG)
async def handle_eng_button(query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    await set_trans_lang(chat_id, thread_id, user_id, TRANS_EN)
    enabled = await get_lang(chat_id, thread_id, user_id)
    await query.message.edit_reply_markup(
        reply_markup=build_lang_submenu(enabled, TRANS_EN)
    )
    await query.answer()


@router.callback_query(F.data == BACK)
async def handle_back(query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    thread_id = query.message.message_thread_id
    user_id = query.from_user.id
    mode = await get_mode(chat_id, thread_id, user_id)
    lang = await get_lang(chat_id, thread_id, user_id)
    await query.message.edit_reply_markup(
        reply_markup=build_mode_keyboard(
            voice_active=mode == VOICE,
            video_note_active=mode == VIDEO_NOTE,
            animation_active=mode == ANIMATION,
            default_active=mode == DEFAULT,
            lang_active=lang,
        )
    )
    await query.answer()


async def _process_media(file_path: str, mode: str) -> str:
    if mode == VIDEO_NOTE:
        media_path = os.path.splitext(file_path)[0] + VIDEO_EXTENSION
        await to_video_note(file_path, media_path)
    elif mode == ANIMATION:
        media_path = os.path.splitext(file_path)[0] + VIDEO_EXTENSION
        await to_animation(file_path, media_path)
    elif mode == DEFAULT:
        media_path = file_path
    else:
        media_path = os.path.splitext(file_path)[0] + VOICE_EXTENSION
        await to_voice(file_path, media_path)
    return media_path


async def _send_media(message: Message, mode: str, media_path: str) -> None:
    if mode == VIDEO_NOTE:
        await message.answer_video_note(FSInputFile(media_path))
    elif mode == ANIMATION:
        await message.answer_animation(FSInputFile(media_path))
    elif mode == DEFAULT:
        await message.answer_document(
            FSInputFile(media_path),
            disable_content_type_detection=True,
        )
    else:
        await message.answer_voice(FSInputFile(media_path))


@router.message(F.text.regexp(r"^https?://\S+$"))
async def handle_link(message: Message, bot: Bot) -> None:
    if not is_supported_link(message.text):
        return
    chat_id = message.chat.id
    thread_id = message.message_thread_id
    user_id = message.from_user.id
    mode = await get_mode(chat_id, thread_id, user_id)
    status = await message.reply(DOWNLOAD_START)
    process_dir = get_process_dir(
        bot, chat_id, user_id, message.message_id
    )
    try:
        file_path = await download(message.text, mode, process_dir)
        media_path = await _process_media(file_path, mode)
    except Exception:
        await status.edit_text(
            DOWNLOAD_FAILED.format(
                random.choice(DOWNLOAD_FAILED_WORDS)
            )
        )
        cleanup_process_dir(process_dir)
        cleanup_user_dir_if_empty(bot, chat_id, user_id)
        cleanup_chat_dir_if_empty(bot, chat_id)
        return
    await _send_media(message, mode, media_path)
    await status.delete()
    cleanup_process_dir(process_dir)
    cleanup_user_dir_if_empty(bot, chat_id, user_id)
    cleanup_chat_dir_if_empty(bot, chat_id)
