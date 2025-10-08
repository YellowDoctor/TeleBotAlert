import json
import machine
import network
import time
import urequests
from machine import Pin
import gc
import socket
import re

# Конфигурация
CONFIG = {
    "wifi_ssid": "",
    "wifi_password": "",
    "api_id": "",
    "api_hash": "",
    "target_channel": "@AutomateBotChanel",
    "monitored_channels": ["@JeniokSay", "@sumyregion", "@sumygo", "@vanek_nikolaev", "@surenasumy"],
    "keywords": ["Шостка", "Шостку", "Шосткой", "Шосткинський"],
    "check_interval": 30,
    "led_pin": 2,
    "ap_ssid": "ESP32_TelegramBot",
    "ap_password": "12345678"
}

# Инициализация LED
led = Pin(CONFIG["led_pin"], Pin.OUT)

def load_config():
    """Загрузка конфигурации из файла"""
    try:
        with open("config.json", "r") as f:
            saved_config = json.load(f)
            CONFIG.update(saved_config)
            return True
    except:
        return False

def save_config():
    """Сохранение конфигурации в файл"""
    try:
        with open("config.json", "w") as f:
            json.dump(CONFIG, f)
        return True
    except:
        return False

def create_access_point():
    """Создание точки доступа для настройки"""
    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    ap.config(essid=CONFIG["ap_ssid"], password=CONFIG["ap_password"])
    
    while not ap.active():
        time.sleep(1)
    
    print(f"Точка доступа создана: {CONFIG['ap_ssid']}")
    print(f"IP адрес: {ap.ifconfig()[0]}")
    return ap

def create_web_server():
    """Создание веб-сервера для настройки"""
    addr = socket.getaddrinfo('0.0.0.0', 80)[0][-1]
    s = socket.socket()
    s.bind(addr)
    s.listen(1)
    
    print("Веб-сервер запущен на порту 80")
    
    while True:
        try:
            cl, addr = s.accept()
            request = cl.recv(1024).decode()
            
            if request.startswith('POST'):
                # Обработка POST запроса с данными формы
                content_length = 0
                for line in request.split('\n'):
                    if 'Content-Length:' in line:
                        content_length = int(line.split(':')[1].strip())
                        break
                
                # Читаем тело запроса
                cl.recv(1024)  # Пропускаем заголовки
                body = cl.recv(content_length).decode()
                
                # Парсим данные формы
                if 'wifi_ssid=' in body:
                    params = {}
                    for param in body.split('&'):
                        if '=' in param:
                            key, value = param.split('=', 1)
                            params[key] = value.replace('+', ' ').replace('%40', '@')
                    
                    # Обновляем конфигурацию
                    CONFIG["wifi_ssid"] = params.get("wifi_ssid", "")
                    CONFIG["wifi_password"] = params.get("wifi_password", "")
                    CONFIG["api_id"] = params.get("api_id", "")
                    CONFIG["api_hash"] = params.get("api_hash", "")
                    CONFIG["target_channel"] = params.get("target_channel", "@AutomateBotChanel")
                    
                    if save_config():
                        response = "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n"
                        response += """
                        <html><head><meta charset="utf-8"></head><body>
                        <h2>Настройки сохранены!</h2>
                        <p>ESP32 перезагрузится через 3 секунды...</p>
                        <script>setTimeout(function(){window.location.href='/';}, 3000);</script>
                        </body></html>
                        """
                        cl.send(response.encode())
                        cl.close()
                        time.sleep(3)
                        machine.reset()
                    else:
                        response = "HTTP/1.1 500 OK\r\nContent-Type: text/html\r\n\r\n"
                        response += "<html><body><h2>Ошибка сохранения!</h2></body></html>"
                        cl.send(response.encode())
                else:
                    response = "HTTP/1.1 400 OK\r\nContent-Type: text/html\r\n\r\n"
                    response += "<html><body><h2>Неверные данные!</h2></body></html>"
                    cl.send(response.encode())
            else:
                # Отправляем HTML форму
                response = "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n"
                response += """
                <html>
                <head>
                    <meta charset="utf-8">
                    <meta name="viewport" content="width=device-width, initial-scale=1">
                    <title>Настройка ESP32 Telegram Bot</title>
                    <style>
                        body { font-family: Arial, sans-serif; margin: 20px; }
                        .form-group { margin-bottom: 15px; }
                        label { display: block; margin-bottom: 5px; font-weight: bold; }
                        input[type="text"], input[type="password"] { 
                            width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; 
                        }
                        button { 
                            background: #007cba; color: white; padding: 10px 20px; 
                            border: none; border-radius: 4px; cursor: pointer; 
                        }
                        button:hover { background: #005a87; }
                        .info { background: #e7f3ff; padding: 10px; border-radius: 4px; margin-bottom: 20px; }
                    </style>
                </head>
                <body>
                    <h1>Настройка ESP32 Telegram Bot</h1>
                    
                    <div class="info">
                        <strong>Инструкция:</strong><br>
                        1. Заполните данные WiFi и Telegram<br>
                        2. Нажмите "Сохранить настройки"<br>
                        3. ESP32 перезагрузится и подключится к WiFi
                    </div>
                    
                    <form method="POST">
                        <div class="form-group">
                            <label>WiFi SSID:</label>
                            <input type="text" name="wifi_ssid" placeholder="Имя вашей WiFi сети" required>
                        </div>
                        
                        <div class="form-group">
                            <label>WiFi Пароль:</label>
                            <input type="password" name="wifi_password" placeholder="Пароль от WiFi" required>
                        </div>
                        
                        <div class="form-group">
                            <label>Telegram API ID:</label>
                            <input type="text" name="api_id" placeholder="Получите на my.telegram.org" required>
                        </div>
                        
                        <div class="form-group">
                            <label>Telegram API Hash:</label>
                            <input type="text" name="api_hash" placeholder="Получите на my.telegram.org" required>
                        </div>
                        
                        <div class="form-group">
                            <label>Целевой канал:</label>
                            <input type="text" name="target_channel" value="@AutomateBotChanel" placeholder="@your_channel">
                        </div>
                        
                        <button type="submit">Сохранить настройки</button>
                    </form>
                    
                    <div style="margin-top: 30px; font-size: 12px; color: #666;">
                        <strong>Мониторим каналы:</strong><br>
                        @JeniokSay, @sumyregion, @sumygo, @vanek_nikolaev, @surenasumy<br><br>
                        <strong>Ключевые слова:</strong><br>
                        Шостка, Шостку, Шосткой, Шосткинський
                    </div>
                </body>
                </html>
                """
                cl.send(response.encode())
            
            cl.close()
            
        except Exception as e:
            print(f"Ошибка веб-сервера: {e}")
            try:
                cl.close()
            except:
                pass

def connect_wifi():
    """Подключение к WiFi"""
    if not CONFIG["wifi_ssid"]:
        return False
        
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    
    if not wlan.isconnected():
        print(f"Подключение к {CONFIG['wifi_ssid']}...")
        wlan.connect(CONFIG['wifi_ssid'], CONFIG['wifi_password'])
        
        max_wait = 10
        while max_wait > 0:
            if wlan.isconnected():
                break
            max_wait -= 1
            print("Ожидание подключения...")
            time.sleep(1)
    
    if wlan.isconnected():
        print(f"WiFi подключен: {wlan.ifconfig()}")
        led.value(1)
        return True
    else:
        print("Ошибка подключения к WiFi")
        led.value(0)
        return False

def get_telegram_updates():
    """Получение обновлений через userbot API"""
    try:
        # Используем userbot API для получения сообщений из каналов
        url = "https://api.telegram.org/bot" + CONFIG.get("bot_token", "") + "/getUpdates"
        params = {
            "timeout": 10,
            "limit": 100
        }
        
        response = urequests.get(url, params=params)
        if response.status_code == 200:
            data = response.json()
            response.close()
            return data.get("result", [])
        else:
            print(f"Ошибка API: {response.status_code}")
            response.close()
            return []
    except Exception as e:
        print(f"Ошибка получения обновлений: {e}")
        return []

def check_keywords(text):
    """Проверка ключевых слов в тексте"""
    if not text:
        return False
    
    text_lower = text.lower()
    for keyword in CONFIG["keywords"]:
        if keyword.lower() in text_lower:
            return True
    return False

def forward_message(chat_id, message_id):
    """Пересылка сообщения в целевой канал"""
    try:
        url = "https://api.telegram.org/bot" + CONFIG.get("bot_token", "") + "/forwardMessage"
        data = {
            "chat_id": CONFIG["target_channel"],
            "from_chat_id": chat_id,
            "message_id": message_id
        }
        
        response = urequests.post(url, json=data)
        if response.status_code == 200:
            print(f"Сообщение переслано: {message_id}")
        else:
            print(f"Ошибка пересылки: {response.status_code}")
        response.close()
    except Exception as e:
        print(f"Ошибка пересылки: {e}")

def process_updates(updates):
    """Обработка обновлений"""
    processed_count = 0
    
    for update in updates:
        if "message" in update:
            message = update["message"]
            chat = message.get("chat", {})
            chat_id = chat.get("id")
            chat_username = chat.get("username", "")
            chat_title = chat.get("title", "")
            
            # Проверяем, что сообщение из мониторимого канала
            is_monitored = False
            if chat_username:
                if f"@{chat_username}" in CONFIG["monitored_channels"]:
                    is_monitored = True
            elif chat_title:
                for channel in CONFIG["monitored_channels"]:
                    if channel.replace("@", "") in chat_title:
                        is_monitored = True
                        break
            
            if is_monitored:
                text = message.get("text", "")
                if check_keywords(text):
                    print(f"Найдены ключевые слова в {chat_title or chat_username}")
                    forward_message(chat_id, message["message_id"])
                    processed_count += 1
    
    return processed_count

def save_last_update_id(update_id):
    """Сохранение ID последнего обработанного обновления"""
    try:
        with open("last_update_id.txt", "w") as f:
            f.write(str(update_id))
    except:
        pass

def load_last_update_id():
    """Загрузка ID последнего обработанного обновления"""
    try:
        with open("last_update_id.txt", "r") as f:
            return int(f.read().strip())
    except:
        return 0

def main():
    """Основной цикл работы"""
    print("Запуск Telegram мониторинг-бота для ESP32")
    
    # Загружаем сохраненную конфигурацию
    if not load_config():
        print("Конфигурация не найдена. Запуск режима настройки...")
        
        # Создаем точку доступа
        ap = create_access_point()
        
        # Запускаем веб-сервер для настройки
        create_web_server()
    
    # Подключение к WiFi
    if not connect_wifi():
        print("Не удалось подключиться к WiFi. Перезагрузка...")
        machine.reset()
    
    # Проверяем наличие необходимых данных
    if not CONFIG["api_id"] or not CONFIG["api_hash"]:
        print("Отсутствуют API данные. Перезагрузка в режиме настройки...")
        machine.reset()
    
    last_update_id = load_last_update_id()
    
    while True:
        try:
            # Получение обновлений
            updates = get_telegram_updates()
            
            if updates:
                # Фильтруем только новые обновления
                new_updates = [u for u in updates if u.get("update_id", 0) > last_update_id]
                
                if new_updates:
                    processed = process_updates(new_updates)
                    if processed > 0:
                        print(f"Обработано {processed} сообщений с ключевыми словами")
                    
                    # Обновляем ID последнего обновления
                    last_update_id = max(u.get("update_id", 0) for u in new_updates)
                    save_last_update_id(last_update_id)
            
            # Индикация работы
            led.value(not led.value())
            
            # Очистка памяти
            gc.collect()
            
            # Пауза между проверками
            time.sleep(CONFIG["check_interval"])
            
        except Exception as e:
            print(f"Ошибка в основном цикле: {e}")
            time.sleep(10)

if __name__ == "__main__":
    main()
