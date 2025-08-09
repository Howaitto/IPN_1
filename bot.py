# bot.py

import asyncio
import logging
logging.basicConfig(level=logging.INFO)

# ⬇️ Импорт компонентов aiogram
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeAllGroupChats,
)

# ⬇️ Импорт конфигурации и компонентов приложения
from app.config import BOT_TOKEN
from app.db import engine, Base
from app.handlers.tickets_menu import router as tickets_menu_router, on_startup_ticket_menu
from app.handlers.auth import router as auth_router
from app.handlers.main_menu import router as main_menu_router
from app.handlers.instructions import router as instructions_router
from app.handlers.tickets import router as tickets_router
from app.handlers.suggestions import router as suggestions_router
from app.handlers.ticket_reactions import router as reactions_router
from app.handlers.ticket_solutions import router as solutions_router
from app.handlers.suggestions_menu import (
    router as suggestions_menu_router,
    on_startup_suggestion_menu,
)
from app.handlers import admin_panel
# Инструкция — меню кнопок в треде
from app.handlers.instructions_menu import router as menu_router, on_startup

# Вновь настраиваем логи (можно заменить на DEBUG)
logging.basicConfig(level=logging.INFO)


# ⬇️ Функция для создания всех таблиц в БД
async def create_tables() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# ⬇️ Устанавливаем команды /start и /menu только в личных чатах
async def configure_bot_commands(bot: Bot) -> None:
    private_commands = [
        BotCommand(command="start", description="Начать работу с ботом IPN"),
        BotCommand(command="menu",  description="Показать главное меню"),
    ]
    # только в приватных чатах
    await bot.set_my_commands(
        private_commands,
        scope=BotCommandScopeAllPrivateChats()
    )
    # в группах — без команд
    await bot.set_my_commands(
        [],
        scope=BotCommandScopeAllGroupChats()
    )


# ⬇️ Основная точка входа
async def main() -> None:
    # 1️⃣ Создаём таблицы
    await create_tables()

    # 2️⃣ Инициализируем бота
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode="Markdown")
    )

    # 3️⃣ Диспетчер + FSM
    dp = Dispatcher(storage=MemoryStorage())

    # 4️⃣ Регистрируем роутеры
    dp.include_router(auth_router)
    dp.include_router(main_menu_router)
    dp.include_router(instructions_router)

    #Сообщить о проблеме в топике
    dp.include_router(tickets_menu_router)
    dp.startup.register(on_startup_ticket_menu)
    # Инструкция-меню: в треде «Инструкции» появится кнопка
    dp.include_router(menu_router)
    dp.startup.register(on_startup)

    dp.include_router(tickets_router)
    dp.include_router(suggestions_router)
    dp.include_router(reactions_router)
    dp.include_router(solutions_router)
    # после того, как вы подключили другие *menu_router
    dp.include_router(suggestions_menu_router)
    dp.startup.register(on_startup_suggestion_menu)
    dp.include_router(admin_panel.router)
    # 5️⃣ Команды только в личных чатах
    await configure_bot_commands(bot)

    # 6️⃣ Запуск polling
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


# ⬇️ Запуск
if __name__ == "__main__":
    asyncio.run(main())
