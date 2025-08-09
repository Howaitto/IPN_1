# app/utils/logger.py

import logging
import sys

# Создаём логгер для всего приложения
logger = logging.getLogger("telbot-ipn")
logger.setLevel(logging.INFO)

# Хендлер, который выводит логи в stdout
handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)

# Формат вывода: время, уровень, имя логгера и сообщение
formatter = logging.Formatter(
    "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
handler.setFormatter(formatter)
logger.addHandler(handler)
