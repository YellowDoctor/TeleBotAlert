#!/usr/bin/env python3
"""
Тестовый скрипт для проверки отправки уведомлений
"""
import asyncio
import json
import os
from telethon import TelegramClient

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")

async def test_notifications():
    """Тестирует отправку уведомлений"""
    if not os.path.exists(CONFIG_FILE):
        print("Файл config.json не найден!")
        return
    
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    
    api_id = cfg["api_id"]
    api_hash = cfg["api_hash"]
    notification_channel = cfg.get("notification_channel", cfg["target_channel"])
    
    session_file = os.path.join(os.path.dirname(__file__), "session")
    client = TelegramClient(session_file, api_id, api_hash)
    
    async with client:
        if not await client.is_user_authorized():
            print("Требуется авторизация. Запустите основной бот сначала.")
            return
        
        try:
            # Тестируем отправку уведомления
            await client.send_message(notification_channel, "🧪 Тестове повідомлення від бота")
            print(f"✅ Тестовое уведомление отправлено в {notification_channel}")
        except Exception as e:
            print(f"❌ Ошибка при отправке: {e}")

if __name__ == "__main__":
    asyncio.run(test_notifications())

