# app/handlers/auth.py

import re
from html import escape

from aiogram import Router
from aiogram.filters.command import Command
from aiogram.types import (
    Message,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    BotCommand,
    BotCommandScopeChat,
)
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext

from app.db import AsyncSessionLocal
from app.models import User
from app.states import AuthStates
from app.utils.email_sender import send_confirmation_email
from app.config import SUPPORT_CHAT_ID, WELCOME_TOPIC_ID
from app.handlers.main_menu import show_main_menu

router = Router()

# Регулярка для части ФИО: только кириллица, первая буква – заглавная
_PART_RE = re.compile(r'^[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)*$')


def validate_fullname(fullname: str) -> bool:
    parts = fullname.split()
    if len(parts) < 2 or len(parts) > 3:
        return False
    return all(_PART_RE.fullmatch(p) for p in parts)


@router.message(Command("start"))
async def start_command(message: Message, state: FSMContext):
    tg_id = message.from_user.id

    # Проверяем, есть ли пользователь в БД
    async with AsyncSessionLocal() as db:
        existing: User | None = await db.get(User, tg_id)

    if existing:
        # Экранируем ФИО из БД
        escaped_fullname = escape(existing.full_name)

        # Ограничиваем команды и показываем меню
        await message.bot.set_my_commands(
            commands=[BotCommand(command="menu", description="Вернуться в главное меню")],
            scope=BotCommandScopeChat(chat_id=message.chat.id),
        )

        # Персонализированное сообщение
        await message.answer(
            f"✅ Вы уже авторизованы как <b>{escaped_fullname}</b>.",
            parse_mode=ParseMode.HTML
        )
        return await show_main_menu(message)

    # Если нового пользователя — запрашиваем ФИО
    await message.answer(
        "Привет! Добро пожаловать в IPN-бот.\n\n"
        "Для начала авторизации введите ваше ФИО в формате:\n"
        "• Моторин Артем Андреевич\n"
        "• Каждое слово – только кириллица, первая буква заглавная."
    )
    await state.set_state(AuthStates.waiting_fullname)
    await state.update_data(telegram_id=tg_id)


@router.message(AuthStates.waiting_fullname)
async def process_fullname(message: Message, state: FSMContext):
    text = message.text.strip()
    if not validate_fullname(text):
        return await message.answer(
            "❌ Некорректный формат ФИО.\n"
            "Введите ФИО в формате: Фамилия Имя (Отчество),\n"
            "каждое слово с заглавной буквы, только кириллица."
        )

    normalized = " ".join(p.capitalize() for p in text.split())
    await state.update_data(full_name=normalized)

    await message.answer("Отлично! Теперь введите ваш корпоративный email (домен @alfabank.ru):")
    await state.set_state(AuthStates.waiting_email)


@router.message(AuthStates.waiting_email)
async def process_email(message: Message, state: FSMContext):
    email = message.text.strip().lower()
    if not email.endswith("@alfabank.ru"):
        return await message.answer(
            "❌ Email должен быть корпоративным (@alfabank.ru). Попробуйте ещё раз."
        )

    code = await send_confirmation_email(email)
    await state.update_data(email=email, code=code)
    await message.answer(f"📬 Код подтверждения отправлен на {email}\nВведите код:")
    await state.set_state(AuthStates.waiting_code)


@router.message(AuthStates.waiting_code)
async def process_code(message: Message, state: FSMContext):
    data = await state.get_data()
    if message.text.strip() != data.get("code"):
        return await message.answer("❌ Неверный код. Попробуйте ещё раз.")

    # Сохраняем пользователя
    user = User(
        id=data["telegram_id"],
        full_name=data["full_name"],
        email=data["email"],
        telegram_id=data["telegram_id"],
        telegram_name=message.from_user.username or "",
    )
    async with AsyncSessionLocal() as db:
        db.add(user)
        await db.commit()
        await db.refresh(user)

    # Уведомление в супергруппе
    escaped_fullname = escape(user.full_name)
    escaped_username = escape(user.telegram_name)
    welcome_text = (
        f"📢 Новый участник: <b>{escaped_fullname}</b> "
        f"(<a href=\"https://t.me/{escaped_username}\">@{escaped_username}</a>)"
    )
    await message.bot.send_message(
        chat_id=SUPPORT_CHAT_ID,
        message_thread_id=WELCOME_TOPIC_ID,
        text=welcome_text,
        parse_mode=ParseMode.HTML,
    )

    # Отправка кнопки-приглашения
    invite = await message.bot.create_chat_invite_link(
        chat_id=SUPPORT_CHAT_ID,
        member_limit=1,
        creates_join_request=False,
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔗 Присоединиться к чату", url=invite.invite_link)
    ]])
    await message.answer(
        "✅ Вы успешно зарегистрированы!\n\n"
        "Нажмите на кнопку, чтобы перейти в главный чат:",
        reply_markup=keyboard,
    )

    # Настройка /menu и показ главного меню
    await message.bot.set_my_commands(
        commands=[BotCommand(command="menu", description="Вернуться в главное меню")],
        scope=BotCommandScopeChat(chat_id=message.chat.id),
    )
    await show_main_menu(message)
    await state.clear()
