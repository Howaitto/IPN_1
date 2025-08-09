# app/handlers/main_menu.py

from aiogram import Router
from aiogram.filters.command import Command
from aiogram.types import Message, InlineKeyboardButton, InlineKeyboardMarkup

from app.config import ADMIN_IDS

router = Router()

async def show_main_menu(message: Message):
    user_id = message.from_user.id

    buttons = [
        [InlineKeyboardButton(text="⚠️ Сообщить о проблеме", callback_data="ticket:start")],
        [InlineKeyboardButton(text="💡 Предложить идею",     callback_data="create_suggestion")],
        [InlineKeyboardButton(text="ℹ️ Инструкции",          callback_data="show_instructions")],
        [InlineKeyboardButton(text="📊 Мои бипки",           callback_data="show_points")],
    ]

    if user_id in ADMIN_IDS:
        buttons.append([InlineKeyboardButton(text="⚙️ Админ-меню", callback_data="admin:panel")])

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer("Выберите действие из меню ниже:", reply_markup=keyboard)

@router.message(Command("menu"))
async def menu_command(message: Message):
    await show_main_menu(message)
