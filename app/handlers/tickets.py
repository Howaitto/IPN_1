# app/handlers/tickets.py

import logging
from html import escape

from aiogram import Router, F
from aiogram.filters.command import CommandStart
from aiogram.filters.state import StateFilter
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from sqlalchemy.future import select

from app.states import TicketStates
from app.db import AsyncSessionLocal
from app.models import Ticket, User
from app.handlers.main_menu import show_main_menu
from app.config import SUPPORT_CHAT_ID, TICKET_TOPIC_ID

router = Router()
logger = logging.getLogger(__name__)

# callback-data constants
CB_START           = "ticket:start"
CB_START_DEEP      = "ticket_start"
CB_SOFTWARE        = "ticket:software:"
CB_CONFIRM         = "ticket:confirm"
CB_EDIT            = "ticket:edit"
CB_EDIT_FIELD      = "ticket:edit_"
CB_BACK            = "main:back"
CB_HELPFUL         = "helpful:"
CB_SAME            = "same_issue:"
CB_SOLUTION_HELPED = "sol_helped:"
CB_SOLUTION_BAYAN  = "sol_bayan:"


def _software_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="AWP",                callback_data=CB_SOFTWARE + "AWP")],
        [InlineKeyboardButton(text="SFA-Call",           callback_data=CB_SOFTWARE + "SFA-Call")],
        [InlineKeyboardButton(text="Citrix",             callback_data=CB_SOFTWARE + "Citrix")],
        [InlineKeyboardButton(text="Проблема со звуком", callback_data=CB_SOFTWARE + "Проблема со звуком")],
        [InlineKeyboardButton(text="Другое…",            callback_data=CB_SOFTWARE + "custom")],
        [InlineKeyboardButton(text="↩️ Отменить",         callback_data=CB_BACK)],
    ])


def _confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=CB_CONFIRM),
            InlineKeyboardButton(text="✏️ Исправить",   callback_data=CB_EDIT),
        ],
        [InlineKeyboardButton(text="↩️ Отменить",      callback_data=CB_BACK)],
    ])


def _edit_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="ПО/Источник",        callback_data=CB_EDIT_FIELD + "software")],
        [InlineKeyboardButton(text="Предусловия",        callback_data=CB_EDIT_FIELD + "precondition")],
        [InlineKeyboardButton(text="Шаги",               callback_data=CB_EDIT_FIELD + "steps")],
        [InlineKeyboardButton(text="Фактический результат", callback_data=CB_EDIT_FIELD + "actual_result")],
        [InlineKeyboardButton(text="Ожидаемый результат",  callback_data=CB_EDIT_FIELD + "expected_result")],
        [InlineKeyboardButton(text="↩️ Отменить",            callback_data=CB_BACK)],
    ])


def _reaction_keyboard(ticket_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="👍 Знаю как помочь", callback_data=CB_HELPFUL + str(ticket_id)),
        InlineKeyboardButton(text="😲 Та же проблема",    callback_data=CB_SAME    + str(ticket_id)),
    ]])


async def _start_flow(source, state: FSMContext):
    await state.clear()
    await state.set_state(TicketStates.waiting_software_choice)

    if isinstance(source, CallbackQuery):
        await source.answer()
        target = source.message
    else:
        target = source

    await target.answer(
        "🐞 Шаг 1/5: Выберите ПО или источник проблемы:",
        reply_markup=_software_keyboard()
    )


@router.callback_query(F.data == CB_START)
async def private_ticket_start(cb: CallbackQuery, state: FSMContext):
    await _start_flow(cb, state)


@router.message(CommandStart(deep_link=CB_START_DEEP))
async def start_ticket_pm(message: Message, state: FSMContext):
    await _start_flow(message, state)


@router.callback_query(F.data.startswith(CB_SOFTWARE))
async def process_software_choice(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    choice = cb.data.split(CB_SOFTWARE, 1)[1]
    if choice == "custom":
        await state.set_state(TicketStates.waiting_software_custom)
        await cb.message.answer("🐞 Введите название вашего ПО:")
    else:
        await state.update_data(software=choice)
        await state.set_state(TicketStates.waiting_precondition)
        await cb.message.answer(
            f"🐞 Вы выбрали: <b>{escape(choice)}</b>\n\n"
            "Шаг 2/5: Опишите подробнее об ошибке в формате (U_1111 04/08/2025 При звонке от 88003553535 возникла ошибка):",
            parse_mode="HTML"
        )


@router.message(StateFilter(TicketStates.waiting_software_custom))
async def process_software_custom(message: Message, state: FSMContext):
    software = message.text.strip()
    await state.update_data(software=software)
    await message.answer(
        f"🐞 Вы ввели: <b>{escape(software)}</b>\n\n"
        "Шаг 2/5: Опишите подробнее об ошибке(U_1111 04/08/2025 При звонке от 88003553535 возникла ошибка)",
        parse_mode="HTML"
    )
    await state.set_state(TicketStates.waiting_precondition)


@router.message(StateFilter(TicketStates.waiting_precondition))
async def process_precondition(message: Message, state: FSMContext):
    await state.update_data(precondition=message.text.strip())
    await message.answer("🐞 Шаг 3/5: Перечислите шаги воспроизведения:")
    await state.set_state(TicketStates.waiting_steps)


@router.message(StateFilter(TicketStates.waiting_steps))
async def process_steps(message: Message, state: FSMContext):
    lines = [l.strip() for l in message.text.splitlines() if l.strip()]
    await state.update_data(steps=lines)
    await message.answer("🐞 Шаг 4/5: Опишите фактический результат:")
    await state.set_state(TicketStates.waiting_actual)


@router.message(StateFilter(TicketStates.waiting_actual))
async def process_actual(message: Message, state: FSMContext):
    await state.update_data(actual_result=message.text.strip())
    await message.answer("🐞 Шаг 5/5: Опишите ожидаемый результат:")
    await state.set_state(TicketStates.waiting_expected)


@router.message(StateFilter(TicketStates.waiting_expected))
async def process_expected(message: Message, state: FSMContext):
    await state.update_data(expected_result=message.text.strip())
    data = await state.get_data()

    summary = (
        "🐞 Проверьте данные перед отправкой:\n\n"
        f"• ПО/Источник: <b>{escape(data['software'])}</b>\n"
        f"• Предусловия: {escape(data['precondition'])}\n"
        "• Шаги:\n" +
        "\n".join(f"  {i+1}. {escape(s)}" for i, s in enumerate(data["steps"])) +
        "\n\n"
        f"• Фактический результат: {escape(data['actual_result'])}\n"
        f"• Ожидаемый результат: {escape(data['expected_result'])}\n\n"
        "Пришлите скриншот или выберите действие ниже."
    )
    await message.answer(summary, parse_mode="HTML", reply_markup=_confirm_keyboard())
    await state.set_state(TicketStates.waiting_confirmation)


@router.message(StateFilter(TicketStates.waiting_confirmation), F.photo)
async def process_screenshot(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    await state.update_data(screenshot=photo_id)
    await message.answer("🎉 Скриншот получен! Теперь нажмите ✅ Подтвердить / ✏️ Исправить / ↩️ Отменить.")


@router.callback_query(F.data == CB_EDIT)
async def ticket_edit(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await state.set_state(TicketStates.waiting_edit_choice)
    await cb.message.edit_text(
        "✏️ Какое поле вы хотите изменить?",
        reply_markup=_edit_keyboard()
    )


@router.callback_query(F.data.startswith(CB_EDIT_FIELD))
async def ticket_edit_field(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    field = cb.data.split(CB_EDIT_FIELD, 1)[1]
    await state.update_data(edit_field=field)
    names = {
        "software": "ПО/Источник",
        "precondition": "Предусловия",
        "steps": "Шаги (по строкам)",
        "actual_result": "Фактический результат",
        "expected_result": "Ожидаемый результат",
    }
    await cb.message.answer(f"✏️ Введите новое значение для «{names[field]}»:")
    await state.set_state(TicketStates.waiting_edit_value)


@router.message(StateFilter(TicketStates.waiting_edit_value))
async def ticket_edit_value(message: Message, state: FSMContext):
    data = await state.get_data()
    field = data["edit_field"]
    new = message.text.strip()
    if field == "steps":
        new = [l.strip() for l in new.splitlines() if l.strip()]
    await state.update_data(**{field: new})

    # Снова показываем итог и варианты действий
    updated = await state.get_data()
    summary = (
        "✏️ Данные обновлены:\n\n"
        f"• ПО/Источник: <b>{escape(updated['software'])}</b>\n"
        f"• Предусловия: {escape(updated['precondition'])}\n"
        "• Шаги:\n" +
        "\n".join(f"  {i+1}. {escape(s)}" for i, s in enumerate(updated["steps"])) +
        "\n\n"
        f"• Фактический результат: {escape(updated['actual_result'])}\n"
        f"• Ожидаемый результат: {escape(updated['expected_result'])}"
    )
    await message.answer(summary, parse_mode="HTML", reply_markup=_confirm_keyboard())
    await state.set_state(TicketStates.waiting_confirmation)


@router.callback_query(F.data == CB_CONFIRM)
async def ticket_confirm(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    data = await state.get_data()

    ticket = Ticket(
        user_id=cb.from_user.id,
        software=data["software"],
        precondition=data["precondition"],
        steps=data["steps"],
        actual_result=data["actual_result"],
        expected_result=data["expected_result"],
    )

    # Сохраняем тикет и сразу достаём пользователя из БД
    async with AsyncSessionLocal() as db:
        db.add(ticket)
        await db.commit()
        await db.refresh(ticket)
        user = await db.get(User, cb.from_user.id)

    # Выбираем ФИО из БД, если оно есть, иначе – fallback на Telegram
    raw_name      = user.full_name if user and user.full_name else (cb.from_user.full_name or "")
    escaped_name  = escape(raw_name)
    raw_username  = cb.from_user.username or "–"
    escaped_uname = escape(raw_username)

    report = (
        f"📌 Ошибка #{ticket.id}\n"
        f"Пользователь: {escaped_name} (@{escaped_uname})\n"
        f"ПО: {escape(ticket.software)}\n"
        f"Предусловия: {escape(ticket.precondition)}\n"
        "Шаги:\n" +
        "\n".join(f"{i+1}. {escape(s)}" for i, s in enumerate(ticket.steps)) +
        "\n\n"
        f"Фактический результат: {escape(ticket.actual_result)}\n"
        f"Ожидаемый результат: {escape(ticket.expected_result)}"
    )

    await cb.bot.send_message(
        chat_id=SUPPORT_CHAT_ID,
        message_thread_id=TICKET_TOPIC_ID,
        text=report,
        parse_mode="HTML",
        reply_markup=_reaction_keyboard(ticket.id),
    )

    if data.get("screenshot"):
        await cb.bot.send_photo(
            chat_id=SUPPORT_CHAT_ID,
            message_thread_id=TICKET_TOPIC_ID,
            photo=data["screenshot"],
            caption=f"🖼 Скриншот к ошибке #{ticket.id}"
        )

    await state.clear()
    await show_main_menu(cb.message)


@router.callback_query(F.data == CB_BACK)
async def ticket_cancel(cb: CallbackQuery, state: FSMContext):
    await cb.answer("↩️ Действие отменено", show_alert=False)
    await state.clear()
    await show_main_menu(cb.message)