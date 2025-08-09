# app/handlers/ticket_reactions.py

from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select, func

from app.db import AsyncSessionLocal
from app.models import TicketReaction
from app.handlers.tickets import CB_HELPFUL, CB_SAME

router = Router(name="ticket_reactions")


@router.callback_query(F.data.startswith(CB_SAME))
async def on_same_issue(cb: CallbackQuery):
    """
    Обработка «😲 Та же проблема» — блокируем повторные клики,
    сохраняем голос и обновляем оба счётчика.
    """
    ticket_id = int(cb.data.replace(CB_SAME, ""))
    user_id   = cb.from_user.id

    async with AsyncSessionLocal() as db:
        # Если уже голосовал — выходим
        existing = await db.scalar(
            select(TicketReaction)
            .where(
                TicketReaction.ticket_id == ticket_id,
                TicketReaction.user_id == user_id,
                TicketReaction.reaction_type == "same_issue"
            )
        )
        if existing:
            await cb.answer("Негодяй, ты уже проголосовал!", show_alert=True)
            return

        # Сохраняем новый «same_issue»
        db.add(TicketReaction(
            ticket_id     = ticket_id,
            user_id       = user_id,
            reaction_type = "same_issue"
        ))
        await db.commit()

        # Считаем оба счётчика
        same_count = await db.scalar(
            select(func.count())
            .where(
                TicketReaction.ticket_id == ticket_id,
                TicketReaction.reaction_type == "same_issue"
            )
        )
        helpful_count = await db.scalar(
            select(func.count())
            .where(
                TicketReaction.ticket_id == ticket_id,
                TicketReaction.reaction_type == "helpful"
            )
        )

    # Строим клавиатуру с двумя кнопками
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=f"👍 Знаю как помочь {helpful_count}",
                callback_data=f"{CB_HELPFUL}{ticket_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text=f"😲 Такая же проблема {same_count}",
                callback_data=f"{CB_SAME}{ticket_id}"
            )
        ],
    ])

    # Обновляем кнопки в исходном сообщении
    await cb.message.edit_reply_markup(reply_markup=kb)
    await cb.answer("Спасибо! Ваш голос учтён.", show_alert=False)
