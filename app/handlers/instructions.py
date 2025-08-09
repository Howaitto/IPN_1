# app/handlers/instructions.py

from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardButton
from app.handlers.main_menu import show_main_menu
from app.handlers.instructions_menu import build_menu

router = Router()


@router.callback_query(F.data == "show_instructions")
async def show_instructions_menu(query: CallbackQuery):
    """
    Показывает пользователю то же меню инструкций, что вы публикуете
    в отдельном треде (URL-кнопки), и добавляет кнопку «Назад в меню».
    """
    await query.answer()

    # Берём «чистое» меню URL-кнопок
    keyboard = build_menu()

    # Добавляем отдельной строкой кнопку «Назад в меню»
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(
            text="⬅️ Назад в меню",
            callback_data="back_to_menu"
        )
    ])

    # Редактируем сообщение, подставляя текст и клавиатуру
    await query.message.edit_text(
        text="Пожалуйста, выберите инструкцию:",
        reply_markup=keyboard
    )


@router.callback_query(F.data == "back_to_menu")
async def back_to_menu(query: CallbackQuery):
    """
    Снимает клавиатуру инструкций и возвращает пользователя в главное меню.
    """
    await query.answer()

    # Убираем inline-клавиатуру
    await query.message.delete_reply_markup()

    # Отправляем (или редактируем) главное меню
    await show_main_menu(query.message)
