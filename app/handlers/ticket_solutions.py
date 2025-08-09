# app/handlers/ticket_solutions.py

import logging
from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select, func

from app.db import AsyncSessionLocal
from app.models import TicketSolution, TicketSolutionReaction, TicketReaction
from app.handlers.tickets import CB_HELPFUL, CB_SOLUTION_HELPED, CB_SOLUTION_BAYAN
from app.config import SUPPORT_CHAT_ID, TICKET_TOPIC_ID

router = Router(name="ticket_solutions")
logger = logging.getLogger(__name__)

# временное хранилище: user_id -> (ticket_id, prompt_message_id)
help_requests: dict[int, tuple[int, int]] = {}


def make_solution_keyboard(sol_id: int, helped: int, bayan: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=f"✅ Решение помогло {helped}",
                callback_data=f"{CB_SOLUTION_HELPED}{sol_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text=f"❌ Баян/Не работает {bayan}",
                callback_data=f"{CB_SOLUTION_BAYAN}{sol_id}"
            )
        ],
    ])


@router.callback_query(F.data.startswith(CB_HELPFUL))
async def on_ticket_helpful(cb: CallbackQuery, bot: Bot):
    """
    1) Сохраняем голос 'helpful'
    2) Обновляем кнопки тикета
    3) Запрашиваем решение в ЛС
    """
    ticket_id = int(cb.data.replace(CB_HELPFUL, ""))
    user_id = cb.from_user.id

    # 1) Голос 'helpful'
    async with AsyncSessionLocal() as db:
        exists = await db.scalar(
            select(TicketReaction)
            .where(
                TicketReaction.ticket_id == ticket_id,
                TicketReaction.user_id == user_id,
                TicketReaction.reaction_type == "helpful"
            )
        )
        if not exists:
            db.add(TicketReaction(
                ticket_id     = ticket_id,
                user_id       = user_id,
                reaction_type = "helpful"
            ))
            await db.commit()

        # пересчёт обоих счётчиков
        helpful_count = await db.scalar(
            select(func.count())
            .where(
                TicketReaction.ticket_id     == ticket_id,
                TicketReaction.reaction_type == "helpful"
            )
        ) or 0
        same_count = await db.scalar(
            select(func.count())
            .where(
                TicketReaction.ticket_id     == ticket_id,
                TicketReaction.reaction_type == "same_issue"
            )
        ) or 0

    # 2) Обновляем inline-кнопки в сообщении с тикетом
    kb_ticket = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=f"👍 Знаю как помочь {helpful_count}",
                callback_data=f"{CB_HELPFUL}{ticket_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text=f"😲 Такая же проблема {same_count}",
                callback_data=f"same_issue:{ticket_id}"
            )
        ],
    ])
    await cb.message.edit_reply_markup(reply_markup=kb_ticket)

    # 3) Запрашиваем текст решения в ЛС
    prompt = await bot.send_message(
        chat_id=user_id,
        text=(
            f"📝 Пришли, пожалуйста, своё решение для тикета #{ticket_id}.\n"
            "После отправки я опубликую его в супергруппе."
        )
    )
    help_requests[user_id] = (ticket_id, prompt.message_id)

    await cb.answer("Смотри личные сообщения бота 👆", show_alert=True)


@router.message(F.chat.type == "private")
async def process_solution_text(message: Message, bot: Bot):
    """
    Ловим любое сообщение в ЛС: если для этого юзера есть запрос,
    публикуем решение и удаляем prompt.
    """
    user_id = message.from_user.id
    if user_id not in help_requests:
        return  # не ждём решения от этого пользователя

    ticket_id, prompt_id = help_requests.pop(user_id)
    solution_text = message.text.strip()
    logger.info(f"Got solution from {user_id} for ticket {ticket_id}: {solution_text!r}")

    # удаляем запрос и само сообщение из ЛС
    try:
        await bot.delete_message(chat_id=user_id, message_id=prompt_id)
        await message.delete()
    except:
        pass

    # сохраняем решение в БД
    async with AsyncSessionLocal() as db:
        sol = TicketSolution(
            ticket_id = ticket_id,
            user_id   = user_id,
            text      = solution_text
        )
        db.add(sol)
        await db.commit()
        await db.refresh(sol)

    # публикуем единым бот-сообщением с кнопками
    user_name  = message.from_user.full_name or message.from_user.username or "–"
    group_text = (
        f"💡 Решение от {user_name} для тикета #{ticket_id}:\n\n"
        f"{solution_text}"
    )
    kb_solution = make_solution_keyboard(sol.id, helped=0, bayan=0)

    await bot.send_message(
        chat_id              = SUPPORT_CHAT_ID,
        message_thread_id    = TICKET_TOPIC_ID,
        text                 = group_text,
        reply_markup         = kb_solution
    )

    # подтверждаем в ЛС
    await bot.send_message(chat_id=user_id, text="Твоё решение опубликовано! Спасибо 🙌")


@router.callback_query(F.data.startswith(CB_SOLUTION_HELPED))
async def on_solution_helped(cb: CallbackQuery):
    """
    Обработка «✅ Решение помогло» — только для тех, кто нажал «Та же проблема».
    """
    sol_id  = int(cb.data.replace(CB_SOLUTION_HELPED, ""))
    user_id = cb.from_user.id

    async with AsyncSessionLocal() as db:
        sol = await db.get(TicketSolution, sol_id)
        if not sol:
            return await cb.answer("Решение не найдено", show_alert=True)

        # проверяем, нажал ли «same_issue» на исходном тикете
        voted_same = await db.scalar(
            select(TicketReaction)
            .where(
                TicketReaction.ticket_id == sol.ticket_id,
                TicketReaction.user_id == user_id,
                TicketReaction.reaction_type == "same_issue"
            )
        )
        if not voted_same:
            return await cb.answer(
                "Отметить решение как полезное могут только те, кто сталкивался с проблемой",
                show_alert=True
            )

        # проверяем повтор
        already = await db.scalar(
            select(TicketSolutionReaction)
            .where(
                TicketSolutionReaction.solution_id == sol_id,
                TicketSolutionReaction.user_id == user_id,
                TicketSolutionReaction.reaction_type == "helped"
            )
        )
        if already:
            return await cb.answer("Ты уже голосовал за это решение!", show_alert=True)

        db.add(TicketSolutionReaction(
            solution_id   = sol_id,
            user_id       = user_id,
            reaction_type = "helped"
        ))
        await db.commit()

        # пересчитываем счётчики
        helped_count = await db.scalar(
            select(func.count())
            .where(
                TicketSolutionReaction.solution_id == sol_id,
                TicketSolutionReaction.reaction_type == "helped"
            )
        ) or 0
        bayan_count = await db.scalar(
            select(func.count())
            .where(
                TicketSolutionReaction.solution_id == sol_id,
                TicketSolutionReaction.reaction_type == "bayan"
            )
        ) or 0

    await cb.message.edit_reply_markup(
        reply_markup=make_solution_keyboard(sol_id, helped_count, bayan_count)
    )
    await cb.answer("Спасибо за обратную связь!", show_alert=False)


@router.callback_query(F.data.startswith(CB_SOLUTION_BAYAN))
async def on_solution_bayan(cb: CallbackQuery):
    """
    Обработка «❌ Баян/Не работает» — любой может, но один раз.
    """
    sol_id  = int(cb.data.replace(CB_SOLUTION_BAYAN, ""))
    user_id = cb.from_user.id

    async with AsyncSessionLocal() as db:
        already = await db.scalar(
            select(TicketSolutionReaction)
            .where(
                TicketSolutionReaction.solution_id == sol_id,
                TicketSolutionReaction.user_id == user_id,
                TicketSolutionReaction.reaction_type == "bayan"
            )
        )
        if already:
            return await cb.answer("Ты уже оценил это решение!", show_alert=True)

        db.add(TicketSolutionReaction(
            solution_id   = sol_id,
            user_id       = user_id,
            reaction_type = "bayan"
        ))
        await db.commit()

        helped_count = await db.scalar(
            select(func.count())
            .where(
                TicketSolutionReaction.solution_id == sol_id,
                TicketSolutionReaction.reaction_type == "helped"
            )
        ) or 0
        bayan_count = await db.scalar(
            select(func.count())
            .where(
                TicketSolutionReaction.solution_id == sol_id,
                TicketSolutionReaction.reaction_type == "bayan"
            )
        ) or 0

    await cb.message.edit_reply_markup(
        reply_markup=make_solution_keyboard(sol_id, helped_count, bayan_count)
    )
    await cb.answer("Твой отзыв учтён!", show_alert=False)
