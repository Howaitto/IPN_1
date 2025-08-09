# app/utils/email_sender.py

import random
import string
from email.message import EmailMessage

import aiosmtplib

from app.config import SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, FROM_EMAIL
from app.utils.logger import logger


async def send_confirmation_email(to_email: str) -> str:
    """
    Генерирует случайный 6-значный код, отправляет его на почту пользователя
    и возвращает этот код для проверки в FSM.
    """
    # 1) Генерация кода: 6 цифр
    code = "".join(random.choices(string.digits, k=6))

    # 2) Формирование письма
    msg = EmailMessage()
    msg["From"] = FROM_EMAIL
    msg["To"] = to_email
    msg["Subject"] = "Код подтверждения для Telegram-бота"
    msg.set_content(
        f"Здравствуйте!\n\n"
        f"Ваш код подтверждения: {code}\n\n"
        f"Не передавайте этот код никому."
    )

    # 3) Отправка через SMTP
    try:
        await aiosmtplib.send(
            msg,
            hostname=SMTP_HOST,
            port=SMTP_PORT,
            username=SMTP_USER,
            password=SMTP_PASSWORD,
            use_tls=True,
        )
        logger.info(f"Confirmation email sent to {to_email}")
    except Exception as e:
        logger.error(f"Failed to send confirmation email to {to_email}: {e}")
        raise

    return code
