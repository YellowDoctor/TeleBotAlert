#!/bin/bash
set -e

echo "🔧 Обновление системы..."
sudo apt update -y && sudo apt upgrade -y

echo "🐍 Установка Python и pip..."
sudo apt install -y python3 python3-pip python3-venv

echo "📦 Создание виртуального окружения..."
python3 -m venv venv
source venv/bin/activate

echo "📚 Установка зависимостей Telethon и необходимых библиотек..."
pip install --upgrade pip
pip install telethon requests aiohttp pytz

echo "⚙️ Установка опциональных пакетов (если бот работает с JSON, логами и MQTT)..."
pip install paho-mqtt python-dotenv

echo "✅ Всё готово!"
echo "Чтобы запустить бота:"
echo "1. source venv/bin/activate"
echo "2. python3 твой_бот.py"
