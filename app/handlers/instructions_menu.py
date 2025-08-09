# app/handlers/instructions_menu.py

from aiogram import F, Router, Bot
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy.future import select

from app.db import AsyncSessionLocal
from app.models import InstructionsMenu

router = Router()

TARGET_CHAT_ID = -1002737260248
TARGET_THREAD_ID = 3

INSTRUCTIONS = [
    ("Ссылки на базу знаний",          "https://t.me/c/2737260248/441"),
    ("Настройка звука",                "https://t.me/c/2737260248/444"),
    ("Установка AWP в офисе",          "https://t.me/c/2737260248/445"),
    ("Работа с Citrix",                "https://t.me/c/2737260248/446"),
    ("Как загрузиться в линию",        "https://t.me/c/2737260248/451"),
    ("Как совершить исходящий звонок", "https://t.me/c/2737260248/457"),
    ("Выгрузка логов",                 "https://t.me/c/2737260248/458"),
]

def build_menu() -> InlineKeyboardMarkup:
    """
    Собирает inline-клавиатуру для инструкций.
    """
    keyboard = [
        [InlineKeyboardButton(text=title, url=url)]
        for title, url in INSTRUCTIONS
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


async def on_startup(bot: Bot):
    """
    Удаляет старое меню инструкций, публикует новое,
    закрепляет его и сохраняет/обновляет запись в БД.
    """
    async with AsyncSessionLocal() as session:
        # Поиск ранее сохраненного меню (id=1)
        rec = (
            await session.execute(
                select(InstructionsMenu).where(InstructionsMenu.id == 1)
            )
        ).scalar_one_or_none()

        # Удаляем предыдущее сообщение (если есть)
        if rec:
            try:
                await bot.delete_message(chat_id=rec.chat_id, message_id=rec.message_id)
            except Exception:
                pass

        # Публикуем новое меню
        sent = await bot.send_message(
            chat_id=TARGET_CHAT_ID,
            message_thread_id=TARGET_THREAD_ID,
            text="Пожалуйста, выберите инструкцию:",
            reply_markup=build_menu()
        )

        # Закрепляем новое меню
        try:
            await bot.pin_chat_message(
                chat_id=TARGET_CHAT_ID,
                message_id=sent.message_id,
                disable_notification=True
            )
        except Exception:
            pass

        # Сохраняем или обновляем запись в БД
        if rec:
            rec.chat_id    = TARGET_CHAT_ID
            rec.thread_id  = TARGET_THREAD_ID
            rec.message_id = sent.message_id
        else:
            session.add(
                InstructionsMenu(
                    id=1,
                    chat_id=TARGET_CHAT_ID,
                    thread_id=TARGET_THREAD_ID,
                    message_id=sent.message_id
                )
            )

        await session.commit()


@router.message(
    F.chat.id == TARGET_CHAT_ID,
    F.message_thread_id == TARGET_THREAD_ID,
    F.pinned_message
)
async def _delete_instruction_pin_notice(message: Message):
    """
    Автоматически удаляет служебное сообщение
    'IPN_BOT закрепил(а)…' в треде инструкций.
    """
    pinned_id = message.pinned_message.message_id

    async with AsyncSessionLocal() as session:
        rec = (
            await session.execute(
                select(InstructionsMenu).where(InstructionsMenu.id == 1)
            )
        ).scalar_one_or_none()

    if rec and rec.message_id == pinned_id:
        try:
            await message.delete()
        except Exception:
            pass
