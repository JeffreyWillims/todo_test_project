from django.conf import settings
from django.core.signing import TimestampSigner

signer = TimestampSigner()


def generate_telegram_link(user_id: int) -> str:
    """
    Генерирует ссылку используя HEX кодирование.
    Это 100% безопасно для Telegram Deep Linking.
    """
    # 1. Создаем подпись (вида "2:timestamp:hash")
    token = signer.sign(str(user_id))

    # 2. Переводим в HEX (получится строка типа "323a...")
    hex_token = token.encode().hex()

    bot_name = getattr(settings, "TELEGRAM_BOT_NAME", "read_workbot")
    return f"https://t.me/{bot_name}?start={hex_token}"


def validate_telegram_token(token: str) -> int:
    """
    Декодирует HEX и проверяет подпись.
    """
    try:
        # 1. Декодируем из HEX обратно в строку
        original_token = bytes.fromhex(token).decode()

        # 2. Проверяем валидность (живёт 10 минут)
        original_user_id = signer.unsign(original_token, max_age=600)
        return int(original_user_id)
    except Exception as e:
        print(f"❌ Token Validation Error: {e}")
        return None
