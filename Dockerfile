FROM python:3.10-slim

# Встановлюємо робочу директорію
WORKDIR /app

# Копіюємо файл із залежностями та встановлюємо їх
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копіюємо код застосунку
COPY . .

# Відкриваємо порт 3000 для HTTP сервера
EXPOSE 3000

# Запускаємо застосунок
CMD ["python", "main.py"]