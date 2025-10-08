import asyncio
import json
import logging
import os
import re
import signal
import sys
from typing import Any, Dict, List, Optional
from collections import deque

from telethon import TelegramClient, events
from telethon.errors import FloodWaitError, RPCError
from telethon.tl import functions
import pytz

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")
SESSION_FILE = os.path.join(os.path.dirname(__file__), "session")
LOG_FILE = os.path.join(os.path.dirname(__file__), "telebot.log")


def setup_logging(verbose: bool) -> None:
    log_level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def write_config_template_if_missing() -> None:
    if os.path.exists(CONFIG_FILE):
        return

    template = {
        "api_id": 123456,
        "api_hash": "YOUR_API_HASH",
        "monitored_channels": ["@example_channel_1", "@example_channel_2"],
        "target_channel": "@your_target_channel",
        "notification_channel": "@your_target_channel",
        "keywords": ["биткоин", "bitcoin", "btc"],
        "match_type": "any",
        "case_sensitive": False,
        "include_forwarded": False,
        "ignore_own_messages": True,
        "verbose_logs": False,
    }

    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(template, f, ensure_ascii=False, indent=2)


def load_config() -> Dict[str, Any]:
    if not os.path.exists(CONFIG_FILE):
        write_config_template_if_missing()
        raise SystemExit(
            "config.json создан. Заполните api_id, api_hash, список monitored_channels и target_channel, затем запустите снова."
        )

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    required_keys = ["api_id", "api_hash", "monitored_channels", "target_channel", "keywords"]
    missing = [k for k in required_keys if k not in cfg or cfg[k] in (None, "", [])]
    if missing:
        raise SystemExit(f"В config.json отсутствуют обязательные поля: {', '.join(missing)}")

    cfg.setdefault("match_type", "any")
    cfg.setdefault("case_sensitive", False)
    cfg.setdefault("include_forwarded", False)
    cfg.setdefault("ignore_own_messages", True)
    cfg.setdefault("verbose_logs", False)
    cfg.setdefault("notification_channel", cfg.get("target_channel"))

    return cfg


async def send_notification(client: TelegramClient, channel: str, message: str) -> None:
    try:
        await client.send_message(channel, message)
        logging.info(f"Уведомление отправлено в {channel}: {message}")
    except Exception as exc:
        logging.error(f"Ошибка при отправке уведомления в {channel}: {exc}")


async def setup_heartbeat_system(client: TelegramClient, channel: str) -> None:
    try:
        try:
            scheduled_messages = await client.get_messages(channel, scheduled=True)
            for msg in scheduled_messages:
                if msg.message and "🔴 Бот зупинено" in msg.message:
                    await client(functions.messages.DeleteScheduledMessagesRequest(
                        peer=channel,
                        id=[msg.id]
                    ))
        except Exception as e:
            logging.debug(f"Не удалось получить отложенные сообщения: {e}")

        from datetime import datetime, timedelta
        utc_now = datetime.now(pytz.UTC)
        schedule_time = utc_now + timedelta(minutes=7)

        await client.send_message(
            channel,
            "🔴 Бот зупинено",
            schedule=schedule_time
        )
        logging.info(f"Создано отложенное сообщение об остановке на {schedule_time.strftime('%H:%M:%S')} UTC")

    except Exception as exc:
        logging.error(f"Ошибка при настройке системы мониторинга: {exc}")


async def update_heartbeat(client: TelegramClient, channel: str) -> None:
    try:
        try:
            scheduled_messages = await client.get_messages(channel, scheduled=True)
            for msg in scheduled_messages:
                if msg.message and "🔴 Бот зупинено" in msg.message:
                    await client(functions.messages.DeleteScheduledMessagesRequest(
                        peer=channel,
                        id=[msg.id]
                    ))
        except Exception as e:
            logging.debug(f"Не удалось получить отложенные сообщения: {e}")

        from datetime import datetime, timedelta
        utc_now = datetime.now(pytz.UTC)
        schedule_time = utc_now + timedelta(minutes=7)

        await client.send_message(
            channel,
            "🔴 Бот зупинено",
            schedule=schedule_time
        )
        logging.debug(f"Обновлено отложенное сообщение на {schedule_time.strftime('%H:%M:%S')} UTC")

    except Exception as exc:
        logging.error(f"Ошибка при обновлении отложенного сообщения: {exc}")


async def cleanup_heartbeat(client: TelegramClient, channel: str) -> None:
    try:
        scheduled_messages = await client.get_messages(channel, scheduled=True)
        for msg in scheduled_messages:
            if msg.message and "🔴 Бот зупинено" in msg.message:
                await client(functions.messages.DeleteScheduledMessagesRequest(
                    peer=channel,
                    id=[msg.id]
                ))
        logging.info("Удалены отложенные сообщения об остановке")
    except Exception as exc:
        logging.error(f"Ошибка при очистке отложенных сообщений: {exc}")


class KeywordFilter:
    def __init__(
        self,
        keywords: List[str],
        match_type: str = "any",
        case_sensitive: bool = False,
    ) -> None:
        self.keywords = [k for k in keywords if isinstance(k, str) and k.strip()]
        self.match_type = match_type
        self.case_sensitive = case_sensitive

        self._compiled_patterns: Optional[List[re.Pattern]] = None
        if self.match_type == "regex":
            flags = 0 if case_sensitive else re.IGNORECASE
            self._compiled_patterns = []
            for pattern in self.keywords:
                try:
                    self._compiled_patterns.append(re.compile(pattern, flags))
                except re.error as exc:
                    logging.warning("Невалидное регулярное выражение '%s': %s", pattern, exc)

    def matches(self, text: Optional[str]) -> bool:
        if not text:
            return False

        if self.match_type == "regex":
            if not self._compiled_patterns:
                return False
            return any(p.search(text) is not None for p in self._compiled_patterns)

        haystack = text if self.case_sensitive else text.lower()
        needles = self.keywords if self.case_sensitive else [k.lower() for k in self.keywords]

        if self.match_type == "all":
            return all(k in haystack for k in needles)
        return any(k in haystack for k in needles)


def extract_text_from_event(event: events.NewMessage.Event) -> str:
    msg = event.message
    parts: List[str] = []
    if msg.message:
        parts.append(msg.message)
    if msg.raw_text and msg.raw_text not in parts:
        parts.append(msg.raw_text)
    if getattr(msg, "caption", None) and msg.caption not in parts:
        parts.append(msg.caption)
    return "\n".join(p for p in parts if p)


async def main() -> None:
    cfg = load_config()
    setup_logging(cfg.get("verbose_logs", False))

    api_id: int = int(cfg["api_id"])
    api_hash: str = str(cfg["api_hash"])
    monitored_channels: List[Any] = list(cfg["monitored_channels"])
    target_channel: Any = cfg["target_channel"]
    notification_channel: Any = cfg.get("notification_channel", target_channel)

    keyword_filter = KeywordFilter(
        keywords=list(cfg["keywords"]),
        match_type=str(cfg.get("match_type", "any")).lower(),
        case_sensitive=bool(cfg.get("case_sensitive", False)),
    )

    include_forwarded = bool(cfg.get("include_forwarded", False))
    ignore_own_messages = bool(cfg.get("ignore_own_messages", True))

    logging.info("Запуск клиента. Если это первый запуск — будет запрошен код в Telegram.")
    client = TelegramClient(SESSION_FILE, api_id, api_hash)

    recently_forwarded = deque(maxlen=5000)
    shutdown_requested = False
    heartbeat_task = None

    def signal_handler(signum, frame):
        nonlocal shutdown_requested
        shutdown_requested = True
        logging.info(f"Получен сигнал {signum}, инициируется остановка бота...")

    signal.signal(signal.SIGINT, signal_handler)
    try:
        signal.signal(signal.SIGTERM, signal_handler)
    except AttributeError:
        pass

    async def heartbeat_loop():
        while not shutdown_requested:
            try:
                await update_heartbeat(client, notification_channel)
                for _ in range(300):  # 5 минут = 300 секунд
                    if shutdown_requested:
                        break
                    await asyncio.sleep(1)
            except Exception as exc:
                logging.error(f"Ошибка в цикле heartbeat: {exc}")
                await asyncio.sleep(60)

    @client.on(events.NewMessage(chats=monitored_channels))
    async def handler(event: events.NewMessage.Event) -> None:
        try:
            if ignore_own_messages and getattr(event.message, "out", False):
                return

            if not include_forwarded and getattr(event.message, "fwd_from", None):
                return

            text = extract_text_from_event(event)
            if not keyword_filter.matches(text):
                return

            dedupe_key = f"{event.chat_id}:{event.message.id}"
            if dedupe_key in recently_forwarded:
                return

            logging.info(
                "Ключевые слова найдены в %s (%s). Пересылаю сообщение id=%s",
                event.chat_id,
                getattr(event.chat, "title", "<unknown>"),
                event.message.id,
            )

            await client.forward_messages(entity=target_channel, messages=event.message)
            recently_forwarded.append(dedupe_key)

        except FloodWaitError as wait_err:
            logging.warning("Flood wait: пауза %s сек", wait_err.seconds)
            await asyncio.sleep(min(wait_err.seconds, 600))
        except RPCError as rpc_err:
            logging.error("RPC ошибка при пересылке: %s", rpc_err)
        except Exception as exc:
            logging.exception("Необработанное исключение в обработчике: %s", exc)

    async with client:
        if not await client.is_user_authorized():
            await client.start()

        try:
            await client.get_entity(target_channel)
            await client.get_entity(notification_channel)
        except Exception as exc:
            logging.error(
                "Не удалось получить канал '%s' или '%s'. Ошибка: %s",
                target_channel,
                notification_channel,
                exc,
            )
            raise

        await setup_heartbeat_system(client, notification_channel)
        await send_notification(client, notification_channel, "🟢 Бот працює")

        logging.info(
            "Мониторинг запущен. Источники: %s -> Цель: %s. Тип совпадения: %s",
            ", ".join(map(str, monitored_channels)),
            target_channel,
            keyword_filter.match_type,
        )
        logging.info("Для остановки нажмите Ctrl+C")

        try:
            heartbeat_task = asyncio.create_task(heartbeat_loop())

            while not shutdown_requested:
                try:
                    await asyncio.wait_for(client.get_me(), timeout=5.0)
                    await asyncio.sleep(1)
                except asyncio.TimeoutError:
                    if shutdown_requested:
                        break
                    continue
                except Exception as exc:
                    if shutdown_requested:
                        break
                    logging.error(f"Ошибка в основном цикле: {exc}")
                    await asyncio.sleep(5)
        finally:
            if heartbeat_task:
                heartbeat_task.cancel()
                try:
                    await heartbeat_task
                except asyncio.CancelledError:
                    pass

            await cleanup_heartbeat(client, notification_channel)

            try:
                await send_notification(client, notification_channel, "🔴 Бот зупинено")
            except Exception as exc:
                logging.error(f"Ошибка при отправке уведомления об остановке: {exc}")

            logging.info("Бот остановлен")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Остановка по запросу пользователя.")
    except SystemExit as e:
        print(f"Системная ошибка: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Критическая ошибка: {e}")
        logging.exception("Необработанное исключение в главном блоке")
        sys.exit(1)
