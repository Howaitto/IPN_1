# app/handlers/suggestions.py

from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from html import escape
from app.db import AsyncSessionLocal
from app.models import Suggestion, User
from app.config import SUPPORT_CHAT_ID, SUGGESTION_TOPIC_ID
from app.handlers.main_menu import show_main_menu
from app.states import SuggestionStates

router = Router()

def _confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="suggest:confirm"),
            InlineKeyboardButton(text="❌ Отменить",     callback_data="suggest:cancel"),
        ]
    ])

@router.callback_query(F.data == "create_suggestion")
async def start_suggestion(query: CallbackQuery, state: FSMContext):
    await state.clear()
    await query.answer()
    await query.message.delete()
    await query.message.answer("💡 Введите название ПО:")
    await state.set_state(SuggestionStates.waiting_software)

@router.message(SuggestionStates.waiting_software)
async def process_suggestion_software(message: Message, state: FSMContext):
    software = message.text.strip()
    await state.update_data(software=software)
    await message.answer(
        "📝 Опишите ваше предложение подробно:\n"
        "(что можно улучшить, как, зачем и т.д.)"
    )
    await state.set_state(SuggestionStates.waiting_text)

@router.message(SuggestionStates.waiting_text)
async def process_suggestion_text(message: Message, state: FSMContext):
    text = message.text.strip()
    await state.update_data(text=text)

    data = await state.get_data()
    summary = (
        f"💡 *Вы собираетесь отправить предложение:*\n\n"
        f"• ПО: {data['software']}\n"
        f"• Текст:\n{data['text']}"
    )

    await message.answer(
        summary,
        parse_mode="Markdown",
        reply_markup=_confirm_keyboard()
    )
    await state.set_state(SuggestionStates.waiting_confirmation)

@router.callback_query(F.data == "suggest:cancel")
async def cancel_suggestion(cb: CallbackQuery, state: FSMContext):
    await cb.answer("❌ Отменено")
    await state.clear()
    await show_main_menu(cb.message)

@router.callback_query(F.data == "suggest:confirm")
async def confirm_suggestion(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await cb.message.delete()

    data = await state.get_data()
    suggestion = Suggestion(
        user_id  = cb.from_user.id,
        software = data["software"],
        text     = data["text"],
    )

    # сохраняем предложение и сразу же достаём пользователя
    async with AsyncSessionLocal() as db:
        db.add(suggestion)
        await db.commit()
        await db.refresh(suggestion)

        user = await db.get(User, cb.from_user.id)

    # берём ФИО из БД, если есть, иначе — из Telegram
    raw_name = user.full_name if user and user.full_name else (cb.from_user.full_name or "")
    escaped_name = escape(raw_name)
    raw_username = cb.from_user.username or "–"
    escaped_username = escape(raw_username)

    report = (
        f"💡 Новое предложение #{suggestion.id}\n"
        f"Пользователь: {escaped_name} (@{escaped_username})\n"
        f"ПО: {escape(suggestion.software)}\n\n"
        f"Текст предложения:\n{escape(suggestion.text)}"
    )

    await cb.bot.send_message(
        chat_id=SUPPORT_CHAT_ID,
        message_thread_id=SUGGESTION_TOPIC_ID,
        text=report,
        parse_mode="HTML"
    )

    # благодарим и возвращаем в меню
    sent = await cb.message.answer("✅ Спасибо за ваше предложение!")
    await sent.delete()
    await state.clear()
    await show_main_menu(cb.message)