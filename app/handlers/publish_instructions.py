# app/handlers/publish_instructions.py

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

# 1. Конфигурация
TARGET_CHAT_ID   = -1002737260248
TARGET_THREAD_ID = 3

# 2. Ваш полный список из 7 инструкций
INSTRUCTIONS = [
    ("Ссылки на базу знаний:",
     "ЮЛ – https://abook/article/30967?step=1\n"
     "ФЛ – https://abook/article/30232?step=1"),
    ("Настройка звука",
     "При загрузке на Citrix во избежание проблем со звуком необходимо проверить настройки.\n"
     "1. Правый клик на значок микрофона в панели задач → Открыть параметры звука.\n"
     "2. Выберите устройство ввода/вывода и отрегулируйте громкость.\n"
     "3. Перейдите на вкладку «Свойства устройства» → «Дополнительные свойства устройства».\n"
     "4. В разделе «Прослушать с данного устройства» поставьте галочку и проверьте микрофон.\n"
     "5. На вкладке «Уровни» установите мощность 65–68.\n"
     "6. В AWP нажмите шестерёнку → Настройки звука → выберите микрофон и наушники → Применить → ОК.\n"
     "7. Закройте AWP полностью и запустите заново с рабочего стола.\n"),
    ("Установка AWP в офисе",
     "1. Откройте Центр программного обеспечения.\n"
     "2. На вкладке «Приложения» найдите AWP 7.22.144.282.46 Balancer и установите.\n"
     "3. После установки откройте AWP и настройте звук.\n"
     "4. Загрузитесь в линию через SFA-Call.\n"),
    ("Работа с Citrix",
     "1. В системном трее нажмите правой кнопкой на иконку Citrix → Расширенные параметры.\n"
     "2. Если версия не 24.2.2000.2031 — обновите по ссылке: https://clck.ru/3NPvhT\n"
     "3. В разделе «Рабочие столы» нажмите на шестерёнку и обновите приложение.\n"
     "4. Выберите «Citrix AWP Test v5» и подключитесь.\n"),
    ("Как загрузиться в линию",
     "1. Откройте AWP.\n"
     "2. Запустите SFA-Call.\n"
     "3. Выберите нужную роль с префиксом «Опти».\n"
     "4. Нажмите «Подключиться».\n"),
    ("Как совершить исходящий звонок",
     "1. На первой линии (где разговор с клиентом) поставьте звонок на «Холд».\n"
     "2. Убедитесь, что нет других активных звонков.\n"
     "3. Нажмите «Позвонить» → введите номер (с «8…») → Подтвердите.\n"),
    ("Выгрузка логов",
     "Для УРМ:\n"
     "1. Полностью закройте AWP.\n"
     "2. Запустите файл «выгрузка логов.bat» на рабочем столе.\n"
     "3. Дождитесь завершения и нажмите любую кнопку.\n"
     "4. Откройте Outlook, напишите письмо на CC_Monitoring@alfabank.ru.\n"
     "5. В теме письма укажите «AWP LOG ФИО», в теле — описание ошибки.\n"
     "6. Файл с логами находится на диске W.\n\n"
     "Для офиса:\n"
     "1. Закройте AWP.\n"
     "2. Запустите тот же «выгрузка логов.bat».\n"),
]

# 3. Словарь для хранения присланных ID
INSTRUCTION_MSG_IDS: dict[int, int] = {}

router = Router()

# 4. Публикуем первые 6 инструкций
@router.message(Command("publish_instructions"))
async def cmd_publish_instructions(message: Message):
    if message.chat.id != TARGET_CHAT_ID or message.message_thread_id != TARGET_THREAD_ID:
        return

    INSTRUCTION_MSG_IDS.clear()
    for idx, (title, content) in enumerate(INSTRUCTIONS[:6], start=1):
        sent = await message.bot.send_message(
            chat_id=message.chat.id,
            message_thread_id=message.message_thread_id,
            text=f"{idx}. {title}\n{content}"
        )
        INSTRUCTION_MSG_IDS[idx] = sent.message_id

    # печатаем сразу в консоль
    print("Published IDs (1–6):", INSTRUCTION_MSG_IDS)
    await message.answer("✅ Опубликовано 6 инструкций, ID напечатаны в консоли.")

# 5. Показываем накопившиеся ID в чате
@router.message(Command("show_ids"))
async def cmd_show_ids(message: Message):
    if message.chat.id != TARGET_CHAT_ID or message.message_thread_id != TARGET_THREAD_ID:
        return

    if not INSTRUCTION_MSG_IDS:
        await message.answer("Словарь пуст. Сначала /publish_instructions")
        return

    lines = [f"{i}: {mid}" for i, mid in INSTRUCTION_MSG_IDS.items()]
    await message.answer("Текущие message_id:\n" + "\n".join(lines))

# 6. Публикуем 7-ю инструкцию отдельно
@router.message(Command("publish_last"))
async def cmd_publish_last(message: Message):
    if message.chat.id != TARGET_CHAT_ID or message.message_thread_id != TARGET_THREAD_ID:
        return

    idx = 7
    title, content = INSTRUCTIONS[idx - 1]
    sent = await message.bot.send_message(
        chat_id=message.chat.id,
        message_thread_id=message.message_thread_id,
        text=f"{idx}. {title}\n{content}"
    )
    INSTRUCTION_MSG_IDS[idx] = sent.message_id

    print(f"Published ID 7: {sent.message_id}")
    await message.answer(f"✅ Опубликована 7-я инструкция, её ID = {sent.message_id}")
