# app/models.py

import enum

from sqlalchemy import (
    Column,
    Integer,
    BigInteger,
    String,
    DateTime,
    Boolean,
    Enum as SQLEnum,
    ForeignKey,
    Text,
    JSON
)
from sqlalchemy.sql import func

from app.db import Base


# 1. Пользователь с флагом администратора
class User(Base):
    __tablename__ = "users"

    id            = Column(Integer, primary_key=True)
    full_name     = Column(String(255), nullable=False)
    email         = Column(String(255), unique=True, nullable=False)
    telegram_id   = Column(BigInteger, unique=True, nullable=False)
    telegram_name = Column(String(64), nullable=True)
    is_admin      = Column(Boolean, default=False, nullable=False)
    registered_at = Column(DateTime(timezone=True), server_default=func.now())


# 2. Статусные перечисления
class TicketStatus(str, enum.Enum):
    pending     = "pending"
    in_progress = "in_progress"
    resolved    = "resolved"
    closed      = "closed"


class SuggestionStatus(str, enum.Enum):
    pending     = "pending"
    in_review   = "in_review"
    implemented = "implemented"
    closed      = "closed"


# 3. Основная модель тикета
class Ticket(Base):
    __tablename__ = "tickets"

    id              = Column(Integer, primary_key=True)
    user_id         = Column(Integer, ForeignKey("users.id"), nullable=False)
    software        = Column(String(100), nullable=False)
    precondition    = Column(Text, nullable=False)
    steps           = Column(JSON, nullable=False)  # Список шагов в JSON
    actual_result   = Column(Text, nullable=False)
    expected_result = Column(Text, nullable=False)
    status          = Column(SQLEnum(TicketStatus), nullable=False, default=TicketStatus.pending)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    closed_at       = Column(DateTime(timezone=True), nullable=True)


# 4. Хранение медиа (скриншоты/видео) для тикетов
class TicketMediaType(str, enum.Enum):
    screenshot = "screenshot"
    video      = "video"


class TicketMedia(Base):
    __tablename__ = "ticket_media"

    id         = Column(Integer, primary_key=True)
    ticket_id  = Column(Integer, ForeignKey("tickets.id"), nullable=False)
    file_id    = Column(String(255), nullable=False)
    media_type = Column(SQLEnum(TicketMediaType), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# 5. Учёт использования инструкций
class InstructionUsage(Base):
    __tablename__ = "instruction_usage"

    id           = Column(Integer, primary_key=True)
    user_id      = Column(Integer, ForeignKey("users.id"), nullable=False)
    instruction  = Column(String(50), nullable=False)
    requested_at = Column(DateTime(timezone=True), server_default=func.now())


# 6. Реакции на тикеты
class TicketReaction(Base):
    __tablename__ = "ticket_reactions"

    id            = Column(Integer, primary_key=True)
    ticket_id     = Column(Integer, ForeignKey("tickets.id"), nullable=False)
    user_id       = Column(Integer, ForeignKey("users.id"), nullable=False)
    reaction_type = Column(String(20), nullable=False)  # 'helpful' / 'same_issue'
    reacted_at    = Column(DateTime(timezone=True), server_default=func.now())


# 7. Модель предложения
class Suggestion(Base):
    __tablename__ = "suggestions"

    id          = Column(Integer, primary_key=True)
    user_id     = Column(Integer, ForeignKey("users.id"), nullable=False)
    software    = Column(String(100), nullable=False)
    text        = Column(Text, nullable=False)
    status      = Column(SQLEnum(SuggestionStatus), nullable=False, default=SuggestionStatus.pending)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())


# 8. Реакции на предложения
class SuggestionReaction(Base):
    __tablename__ = "suggestion_reactions"

    id             = Column(Integer, primary_key=True)
    suggestion_id  = Column(Integer, ForeignKey("suggestions.id"), nullable=False)
    user_id        = Column(Integer, ForeignKey("users.id"), nullable=False)
    reaction_type  = Column(String(20), nullable=False)  # 'idea' / 'bayan'
    reacted_at     = Column(DateTime(timezone=True), server_default=func.now())


# 9. История начисления баллов
class PointsHistory(Base):
    __tablename__ = "points_history"

    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    action     = Column(String(50), nullable=False)  # 'auth', 'ticket', 'instruction', ...
    points     = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# 10. Логирование действий
class Log(Base):
    __tablename__ = "logs"

    id          = Column(Integer, primary_key=True)
    user_id     = Column(Integer, ForeignKey("users.id"), nullable=False)
    action_type = Column(String(50), nullable=False)
    context     = Column(Text, nullable=True)
    timestamp   = Column(DateTime(timezone=True), server_default=func.now())


# 11. Схемы решений тикетов
class TicketSolution(Base):
    __tablename__ = "ticket_solutions"

    id         = Column(Integer, primary_key=True)
    ticket_id  = Column(Integer, ForeignKey("tickets.id"), nullable=False)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    text       = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class TicketSolutionReaction(Base):
    __tablename__ = "ticket_solution_reactions"

    id            = Column(Integer, primary_key=True)
    solution_id   = Column(Integer, ForeignKey("ticket_solutions.id"), nullable=False)
    user_id       = Column(Integer, ForeignKey("users.id"), nullable=False)
    reaction_type = Column(String(20), nullable=False)  # 'helped' / 'bayan'
    reacted_at    = Column(DateTime(timezone=True), server_default=func.now())


# 12. Меню публикаций (инструкции, тикеты, предложения)
class SuggestionsMenu(Base):
    __tablename__ = "suggestions_menu"

    id         = Column(Integer, primary_key=True)
    chat_id    = Column(BigInteger, nullable=False)
    thread_id  = Column(BigInteger, nullable=False)
    message_id = Column(Integer, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class TicketMenu(Base):
    __tablename__ = "ticket_menu"

    id         = Column(Integer, primary_key=True)
    chat_id    = Column(BigInteger, nullable=False)
    thread_id  = Column(BigInteger, nullable=False)
    message_id = Column(Integer, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class InstructionsMenu(Base):
    __tablename__ = "instructions_menu"

    id         = Column(Integer, primary_key=True)
    chat_id    = Column(BigInteger, nullable=False)
    thread_id  = Column(BigInteger, nullable=False)
    message_id = Column(Integer, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
