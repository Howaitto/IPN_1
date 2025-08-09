# app/handlers/admin_panel.py

from html import escape

from aiogram import Router, F
from aiogram.types import (
    CallbackQuery,
    Message,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.fsm.context import FSMContext
from sqlalchemy.future import select

from app.db import AsyncSessionLocal
from app.models import Ticket, Suggestion, User
from app.config import ADMIN_IDS, SUPPORT_CHAT_ID, TICKET_TOPIC_ID, SUGGESTION_TOPIC_ID
from app.handlers.main_menu import show_main_menu

router = Router()

# in-memory ожидания
pending_ticket_media: dict[int, tuple[int, str]] = {}
pending_sugg_admin: dict[int, int] = {}            # admin_id → suggestion_id
pending_sugg_user: dict[int, tuple[int, int]] = {}  # user_id → (suggestion_id, admin_id)


# 1) Главное админ-меню
@router.callback_query(F.data == "admin:panel")
async def admin_panel(cb: CallbackQuery):
    await cb.answer()
    if cb.from_user.id not in ADMIN_IDS:
        return await cb.answer("⛔ Доступ запрещён", show_alert=True)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🐞 Действия с тикетами",
                callback_data="admin:tickets"
            )
        ],
        [
            InlineKeyboardButton(
                text="💡 Действия с предложениями",
                callback_data="admin:suggestions"
            )
        ],
        [
            InlineKeyboardButton(
                text="📊 Действия с баллами",
                callback_data="admin:points"
            )
        ],
        [
            InlineKeyboardButton(
                text="↩️ Назад в главное меню",
                callback_data="back_to_menu"
            )
        ],
    ])
    await cb.message.edit_text("👑 Админ-меню — выберите раздел:", reply_markup=kb)


# 2) Список последних 10 тикетов
@router.callback_query(F.data == "admin:tickets")
async def admin_list_tickets(cb: CallbackQuery):
    await cb.answer()
    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(
                select(Ticket)
                .order_by(Ticket.created_at.desc())
                .limit(10)
            )
        ).scalars().all()

    buttons: list[list[InlineKeyboardButton]] = []
    for t in rows:
        short = t.precondition.strip().splitlines()[0][:30]
        buttons.append([
            InlineKeyboardButton(
                text=f"#{t.id} — {escape(short)}",
                callback_data=f"admin:ticket:{t.id}"
            )
        ])
    buttons.append([
        InlineKeyboardButton(
            text="↩️ Назад",
            callback_data="admin:panel"
        )
    ])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await cb.message.edit_text("📋 Выберите тикет для управления:", reply_markup=kb)


# 3) Детали тикета + админ-кнопки
@router.callback_query(F.data.startswith("admin:ticket:"))
async def admin_show_ticket(cb: CallbackQuery):
    await cb.answer()
    ticket_id = int(cb.data.rsplit(":", 1)[1])

    async with AsyncSessionLocal() as db:
        ticket = await db.get(Ticket, ticket_id)
        user   = await db.get(User, ticket.user_id)

    lines = [
        f"🐞 Тикет #{ticket.id}",
        f"Пользователь: {escape(user.full_name)} (@{escape(user.telegram_name or '–')})",
        f"ПО: {escape(ticket.software)}",
        f"Предусловия: {escape(ticket.precondition)}",
        "Шаги:",
    ]
    for i, step in enumerate(ticket.steps, start=1):
        lines.append(f"  {i}. {escape(step)}")
    lines += [
        f"\nФактический результат: {escape(ticket.actual_result)}",
        f"Ожидаемый результат: {escape(ticket.expected_result)}",
        f"Статус: {ticket.status}"
    ]
    text = "\n".join(lines)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="📸 Запросить скриншот",
                callback_data=f"admin:req_photo:{ticket.id}"
            ),
            InlineKeyboardButton(
                text="🎥 Запросить видео",
                callback_data=f"admin:req_video:{ticket.id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text="✅ Отметить как решённый",
                callback_data=f"admin:resolve:{ticket.id}"
            ),
            InlineKeyboardButton(
                text="🗑️ Закрыть тикет",
                callback_data=f"admin:close_ticket:{ticket.id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text="↩️ Назад к списку",
                callback_data="admin:tickets"
            ),
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data="back_to_menu"
            ),
        ],
    ])

    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=kb)


# 4a) Запрос скриншота
@router.callback_query(F.data.startswith("admin:req_photo:"))
async def admin_request_photo(cb: CallbackQuery):
    await cb.answer("✅ Запрос отправлен автору", show_alert=True)
    ticket_id = int(cb.data.rsplit(":", 1)[1])

    async with AsyncSessionLocal() as db:
        ticket = await db.get(Ticket, ticket_id)

    pending_ticket_media[ticket.user_id] = (ticket_id, "photo")
    await cb.bot.send_message(
        chat_id=ticket.user_id,
        text=(
            f"📸 Администратор просит прислать скриншот для тикета #{ticket_id}.\n"
            "Пришлите фото в этот чат."
        )
    )


# 4b) Запрос видео
@router.callback_query(F.data.startswith("admin:req_video:"))
async def admin_request_video(cb: CallbackQuery):
    await cb.answer("✅ Запрос отправлен автору", show_alert=True)
    ticket_id = int(cb.data.rsplit(":", 1)[1])

    async with AsyncSessionLocal() as db:
        ticket = await db.get(Ticket, ticket_id)

    pending_ticket_media[ticket.user_id] = (ticket_id, "video")
    await cb.bot.send_message(
        chat_id=ticket.user_id,
        text=(
            f"🎥 Администратор просит прислать видео для тикета #{ticket_id}.\n"
            "Пришлите файл в этот чат."
        )
    )


# 5) Обработка входящего фото от автора
@router.message(
    F.chat.type == "private",
    lambda m: m.from_user.id in pending_ticket_media,
    F.photo
)
async def handle_user_photo(message: Message):
    user_id = message.from_user.id
    ticket_id, media_type = pending_ticket_media.pop(user_id)

    if media_type != "photo":
        return await message.answer("❌ Ожидался скриншот.")

    await message.answer("✅ Скриншот получен и отправлен в поддержку")
    await message.bot.send_photo(
        chat_id=SUPPORT_CHAT_ID,
        message_thread_id=TICKET_TOPIC_ID,
        photo=message.photo[-1].file_id,
        caption=f"📸 Доп. скриншот к тикету #{ticket_id}"
    )


# 6) Обработка входящего видео от автора
@router.message(
    F.chat.type == "private",
    lambda m: m.from_user.id in pending_ticket_media,
    F.video
)
async def handle_user_video(message: Message):
    user_id = message.from_user.id
    ticket_id, media_type = pending_ticket_media.pop(user_id)

    if media_type != "video":
        return await message.answer("❌ Ожидалось видео.")

    await message.answer("✅ Видео получено и отправлено в поддержку")
    await message.bot.send_video(
        chat_id=SUPPORT_CHAT_ID,
        message_thread_id=TICKET_TOPIC_ID,
        video=message.video.file_id,
        caption=f"🎥 Доп. видео к тикету #{ticket_id}"
    )


# 7) Пометка тикета как решённого
@router.callback_query(F.data.startswith("admin:resolve:"))
async def admin_resolve_ticket(cb: CallbackQuery):
    await cb.answer("✅ Тикет отмечен как решённый", show_alert=True)
    ticket_id = int(cb.data.rsplit(":", 1)[1])

    async with AsyncSessionLocal() as db:
        ticket = await db.get(Ticket, ticket_id)
        ticket.status = "resolved"
        await db.commit()

    await cb.bot.send_message(
        chat_id=SUPPORT_CHAT_ID,
        message_thread_id=TICKET_TOPIC_ID,
        text=f"✅ Тикет #{ticket_id} отмечен как решённый администратором."
    )


# 8) Закрыть тикет окончательно
@router.callback_query(F.data.startswith("admin:close_ticket:"))
async def admin_close_ticket(cb: CallbackQuery):
    await cb.answer("🗑️ Тикет закрыт", show_alert=True)
    ticket_id = int(cb.data.rsplit(":", 1)[1])

    async with AsyncSessionLocal() as db:
        ticket = await db.get(Ticket, ticket_id)
        ticket.status = "closed"
        await db.commit()

    await cb.bot.send_message(
        chat_id=SUPPORT_CHAT_ID,
        message_thread_id=TICKET_TOPIC_ID,
        text=f"🗑️ Тикет #{ticket_id} закрыт."
    )


# 9) Список последних 10 предложений
@router.callback_query(F.data == "admin:suggestions")
async def admin_list_suggestions(cb: CallbackQuery):
    await cb.answer()
    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(
                select(Suggestion)
                .order_by(Suggestion.created_at.desc())
                .limit(10)
            )
        ).scalars().all()

    buttons: list[list[InlineKeyboardButton]] = []
    for s in rows:
        short = s.text.strip().splitlines()[0][:30]
        buttons.append([
            InlineKeyboardButton(
                text=f"#{s.id} — {escape(short)}",
                callback_data=f"admin:sugg:{s.id}"
            )
        ])
    buttons.append([
        InlineKeyboardButton(
            text="↩️ Назад",
            callback_data="admin:panel"
        )
    ])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await cb.message.edit_text("📋 Выберите предложение для управления:", reply_markup=kb)


# 10) Детали предложения + actions
@router.callback_query(F.data.startswith("admin:sugg:"))
async def admin_show_suggestion(cb: CallbackQuery):
    await cb.answer()
    sugg_id = int(cb.data.rsplit(":", 1)[1])

    async with AsyncSessionLocal() as db:
        sugg = await db.get(Suggestion, sugg_id)
        user = await db.get(User, sugg.user_id)

    text = (
        f"💡 Предложение #{sugg.id}\n"
        f"Пользователь: {escape(user.full_name)} (@{escape(user.telegram_name or '–')})\n"
        f"ПО: {escape(sugg.software)}\n"
        f"Текст:\n{escape(sugg.text)}\n"
        f"Статус: {sugg.status}"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="❓ Запросить доп. информацию",
                callback_data=f"admin:req_info:{sugg.id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="✅ Отметить как реализованное",
                callback_data=f"admin:implement:{sugg.id}"
            ),
            InlineKeyboardButton(
                text="🗑️ Закрыть предложение",
                callback_data=f"admin:close_sugg:{sugg.id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="↩️ Назад к списку",
                callback_data="admin:suggestions"
            ),
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data="back_to_menu"
            )
        ],
    ])

    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=kb)


# 11a) Запрос доп. информации у автора предложения
@router.callback_query(F.data.startswith("admin:req_info:"))
async def admin_request_info(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    sugg_id = int(cb.data.rsplit(":", 1)[1])
    pending_sugg_admin[cb.from_user.id] = sugg_id

    await cb.message.answer("✏️ Напишите, какую дополнительную информацию запросить у автора:")
    await state.set_state("admin:waiting_sugg_info")


# 11b) Принимаем текст запроса от админа и шлём автору
@router.message(
    F.chat.type == "private",
    F.state == "admin:waiting_sugg_info"
)
async def handle_sugg_info_request(message: Message, state: FSMContext):
    admin_id = message.from_user.id
    sugg_id = pending_sugg_admin.pop(admin_id)
    question = message.text.strip()

    async with AsyncSessionLocal() as db:
        sugg = await db.get(Suggestion, sugg_id)

    await message.bot.send_message(
        chat_id=sugg.user_id,
        text=(
            f"❓ Администратор запросил по предложению #{sugg_id}:\n\n"
            f"{escape(question)}"
        )
    )
    pending_sugg_user[sugg.user_id] = (sugg_id, admin_id)

    await message.answer("✅ Вопрос отправлен автору.")
    await state.clear()


# 11c) Получаем ответ от автора и шлём админу
@router.message(
    F.chat.type == "private",
    lambda m: m.from_user.id in pending_sugg_user,
    F.text
)
async def handle_sugg_author_reply(message: Message):
    user_id = message.from_user.id
    sugg_id, admin_id = pending_sugg_user.pop(user_id)
    answer_text = message.text or ""

    await message.answer("✅ Ваш ответ получен, администратор уведомлен.")
    await message.bot.send_message(
        chat_id=admin_id,
        text=(
            f"✉️ Ответ автора по предложению #{sugg_id}:\n\n"
            f"{escape(answer_text)}"
        )
    )


# 12) Назад в главное меню
@router.callback_query(F.data == "back_to_menu")
async def admin_back_to_main(cb: CallbackQuery):
    await cb.answer()
    await show_main_menu(cb.message)
