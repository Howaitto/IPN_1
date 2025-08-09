# 1. Базовый образ с Python
FROM python:3.11-slim

# 2. Рабочая директория внутри контейнера
WORKDIR /app

# 3. Копируем весь проект
COPY . /app

# 4. Обновляем pip и устанавливаем зависимости
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 5. Отключаем буферизацию вывода (логи сразу в консоль)
ENV PYTHONUNBUFFERED=1

# 6. Точка входа: исполняем bot.py
CMD ["python", "bot.py"]
