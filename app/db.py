# app/db.py

import os
from sqlalchemy import Column, Integer, BigInteger, DateTime, func       # ← добавили эти импорты
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import DATABASE_URL

# 1) Создаём асинхронный движок по URL из конфига
engine = create_async_engine(
    DATABASE_URL,
    echo=True,
)

# 2) Настраиваем фабрику асинхронных сессий
AsyncSessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# 3) Базовый класс для всех моделей
Base = declarative_base()

# 4) Функция-генератор для получения сессии в хэндлерах/тестах
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

# ———————————————————————————————————————————————————————————————
# 5) Модель для хранения единственной записи меню инструкций
# ———————————————————————————————————————————————————————————————
class InstructionMenu(Base):
    __tablename__ = "instruction_menu"

    # всегда будет ровно одна запись с id=1
    id         = Column(Integer, primary_key=True, default=1)
    chat_id    = Column(BigInteger, nullable=False)
    thread_id  = Column(BigInteger, nullable=False)
    message_id = Column(Integer, nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
