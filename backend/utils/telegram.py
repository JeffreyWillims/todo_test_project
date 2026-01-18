import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class TelegramService:
    @staticmethod
    def send_message(chat_id: int, text: str) -> bool:
        """
        Отправляет сообщение через Telegram Bot API.
        Возвращает True, если успешно.
        """
        if not settings.TELEGRAM_BOT_TOKEN:
            logger.warning("TELEGRAM_BOT_TOKEN not set, skipping message.")
            return False

        url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}

        try:
            response = requests.post(url, json=payload, timeout=5)
            response.raise_for_status()
            return True
        except requests.RequestException as e:
            logger.error(f"Failed to send Telegram message to {chat_id}: {e}")
            # Здесь можно рейзить исключение, если хотим, чтобы Celery сделал Retry
            raise e
