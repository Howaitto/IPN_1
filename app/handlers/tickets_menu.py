# app/handlers/tickets_menu.py

from aiogram import F, Router, Bot
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy.future import select

from app.db import AsyncSessionLocal
from app.models import TicketMenu
from app.config import SUPPORT_CHAT_ID, TICKET_TOPIC_ID
from app.handlers.tickets import CB_START_DEEP

router = Router()


def build_ticket_menu(deep_link: str) -> InlineKeyboardMarkup:
    """
    Строит меню для тикетов с кнопкой “🐞 Сообщить о проблеме”.
    """
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐞 Сообщить о проблеме", url=deep_link)]
    ])


async def on_startup_ticket_menu(bot: Bot):
    """
    При старте удаляет старое меню тикетов (если есть),
    отправляет новое сообщение с кнопкой, закрепляет его
    и сохраняет ID в базе.
    """
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(TicketMenu).where(TicketMenu.id == 2)
        )
        menu_record = result.scalar_one_or_none()

        # Удаляем прошлое сообщение (если сохранилось)
        if menu_record:
            try:
                await bot.delete_message(
                    chat_id=menu_record.chat_id,
                    message_id=menu_record.message_id
                )
                print("DEBUG: старое меню тикетов удалено")
            except Exception as e:
                print("DEBUG: ошибка при удалении старого меню тикетов:", e)

        # Составляем ссылку deep link
        me = await bot.get_me()
        deep_link = f"https://t.me/{me.username}?start={CB_START_DEEP}"

        # Отправляем новое сообщение меню тикетов
        sent = await bot.send_message(
            chat_id=SUPPORT_CHAT_ID,
            message_thread_id=TICKET_TOPIC_ID,
            text="Для регистрации ошибки нажмите кнопку ниже:",
            reply_markup=build_ticket_menu(deep_link)
        )

        # Закрепляем только что отправленное сообщение
        try:
            await bot.pin_chat_message(
                chat_id=SUPPORT_CHAT_ID,
                message_id=sent.message_id,
                disable_notification=True
            )
            print("DEBUG: меню тикетов закреплено, id =", sent.message_id)
        except Exception as e:
            print("DEBUG: не удалось закрепить меню тикетов:", e)

        # Сохраняем или обновляем запись в БД
        if menu_record:
            menu_record.chat_id = SUPPORT_CHAT_ID
            menu_record.thread_id = TICKET_TOPIC_ID
            menu_record.message_id = sent.message_id
        else:
            session.add(TicketMenu(
                id=2,
                chat_id=SUPPORT_CHAT_ID,
                thread_id=TICKET_TOPIC_ID,
                message_id=sent.message_id
            ))

        await session.commit()
        print("DEBUG: запись меню тикетов обновлена")


@router.message(
    F.chat.id == SUPPORT_CHAT_ID,
    F.message_thread_id == TICKET_TOPIC_ID,
    F.pinned_message
)
async def _delete_ticket_pin_notification(message: Message):
    """
    Удаляет системное сообщение “Бот закрепил(а)…”
    в том же топике, где мы закрепили меню тикетов.
    """
    pinned_id = message.pinned_message.message_id

    # Проверяем, совпадает ли ID закреплённого
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(TicketMenu).where(TicketMenu.id == 2)
        )
        rec = result.scalar_one_or_none()

    if rec and rec.message_id == pinned_id:
        try:
            await message.delete()
            print("DEBUG: уведомление о закреплении удалено")
        except Exception as e:
            print("DEBUG: не удалось удалить уведомление о закреплении:", e)
