import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN        = os.getenv("BOT_TOKEN", "")
DATABASE_URL     = os.getenv("DATABASE_URL", "")
BOT_USERNAME = os.getenv("BOT_USERNAME", "TG_IPN_BOT")
# Chat IDs и Topic IDs супергруппы
SUPPORT_CHAT_ID  = int(os.getenv("SUPPORT_CHAT_ID", "0"))     # ID супергруппы
WELCOME_TOPIC_ID = int(os.getenv("WELCOME_TOPIC_ID", "0"))    # ID темы «Welcome»
TICKET_TOPIC_ID  = int(os.getenv("TICKET_TOPIC_ID", "0"))     # ID темы для тикетов
SUGGESTION_TOPIC_ID = int(os.getenv("SUGGESTION_TOPIC_ID", "0"))
ADMIN_IDS = {7490174985, 178150992}
# SMTP
SMTP_HOST        = os.getenv("SMTP_HOST", "smtp.yandex.ru")
SMTP_PORT        = int(os.getenv("SMTP_PORT", 465))
SMTP_USER        = os.getenv("SMTP_USER", "")
SMTP_PASSWORD    = os.getenv("SMTP_PASSWORD", "")
FROM_EMAIL       = os.getenv("FROM_EMAIL", "")
