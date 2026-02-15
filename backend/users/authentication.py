import uuid

from django.contrib.auth.models import User
from rest_framework import authentication, exceptions

from .models import TelegramUser


class TelegramAuthentication(authentication.BaseAuthentication):
    """
    Авторизация по заголовку X-Telegram-ID.
    Если юзера нет - создает его автоматически.
    """

    def authenticate(self, request):
        # Ищем заголовок или параметр запроса
        telegram_id = request.headers.get("X-Telegram-ID") or request.query_params.get(
            "telegram_id"
        )

        if not telegram_id:
            return None

        try:
            telegram_id = int(telegram_id)
        except ValueError:
            raise exceptions.AuthenticationFailed("Telegram ID must be an integer")

        try:
            profile = TelegramUser.objects.select_related("user").get(
                telegram_id=telegram_id
            )
            return (profile.user, None)
        except TelegramUser.DoesNotExist:
            # Юзера нет? Создаем нового (Auto-registration)
            return self._create_new_user(telegram_id)

    def _create_new_user(self, telegram_id):
        # Генерируем уникальный username, так как Django требует его
        # Используем префикс tg_ чтобы отличать от админов
        username = f"tg_{telegram_id}"

        # Если вдруг такой юзер уже есть в auth_user (но нет в telegram_user),
        # добавляем рандом, чтобы не упасть
        if User.objects.filter(username=username).exists():
            username = f"tg_{telegram_id}_{str(uuid.uuid4())[:8]}"

        user = User.objects.create_user(username=username)

        # Создаем профиль
        TelegramUser.objects.create(user=user, telegram_id=telegram_id)

        return (user, None)
