# app/handlers/suggestions_menu.py

import logging
from sqlalchemy.future import select

from aiogram import Router, Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram import F
from aiogram.types import Message
from app.db import AsyncSessionLocal
from app.config import SUPPORT_CHAT_ID, SUGGESTION_TOPIC_ID, BOT_USERNAME
from app.models import SuggestionsMenu

router = Router()
logger = logging.getLogger(__name__)


def build_inline_menu() -> InlineKeyboardMarkup:
    """
    Кнопка «Есть предложение по улучшению сервиса».
    При нажатии переводит пользователя в ЛС бота с deep link `/start=create_suggestion`.
    """
    deep_link = f"https://t.me/{BOT_USERNAME}?start=create_suggestion"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💡 Есть предложение по улучшению сервиса",
                    url=deep_link
                )
            ]
        ]
    )


async def on_startup_suggestion_menu(bot: Bot):
    """
    Публикует (или обновляет) закреплённое сообщение с кнопкой
    в топике предложений супергруппы.
    """
    async with AsyncSessionLocal() as session:
        rec = (
            await session.execute(
                select(SuggestionsMenu).where(SuggestionsMenu.id == 3)
            )
        ).scalar_one_or_none()

        if rec:
            try:
                await bot.delete_message(rec.chat_id, rec.message_id)
                await bot.unpin_all_chat_messages(
                    chat_id=rec.chat_id,
                    message_thread_id=rec.thread_id
                )
            except Exception as e:
                logger.warning("Не смог удалить старое сообщение предложений: %s", e)

        sent = await bot.send_message(
            chat_id=SUPPORT_CHAT_ID,
            message_thread_id=SUGGESTION_TOPIC_ID,
            text="💡 Чтобы предложить улучшение сервиса — нажмите кнопку ниже:",
            reply_markup=build_inline_menu()
        )

        await bot.pin_chat_message(
            chat_id=SUPPORT_CHAT_ID,
            message_id=sent.message_id,
            disable_notification=True
        )

        if rec:
            rec.chat_id    = SUPPORT_CHAT_ID
            rec.thread_id  = SUGGESTION_TOPIC_ID
            rec.message_id = sent.message_id
        else:
            session.add(
                SuggestionsMenu(
                    id=3,
                    chat_id=SUPPORT_CHAT_ID,
                    thread_id=SUGGESTION_TOPIC_ID,
                    message_id=sent.message_id
                )
            )

        await session.commit()
@router.message(
    F.chat.id == SUPPORT_CHAT_ID,
    F.message_thread_id == SUGGESTION_TOPIC_ID,
    F.pinned_message  # ловим сервисное сообщение о пине
)
async def _delete_pin_notification(message: Message):
    """
    Удаляет служебное сообщение 'IPN_BOT pinned ...' в топике предложений,
    как только бот запинил наше меню.
    """
    pinned_id = message.pinned_message.message_id

    # Проверяем, что это именно наш SuggestionsMenu
    async with AsyncSessionLocal() as session:
        rec = (
            await session.execute(
                select(SuggestionsMenu).where(SuggestionsMenu.id == 3)
            )
        ).scalar_one_or_none()

    if rec and rec.message_id == pinned_id:
        try:
            await message.delete()
        except Exception as e:
            logger.warning("Не смог удалить уведомление о закреплении: %s", e)