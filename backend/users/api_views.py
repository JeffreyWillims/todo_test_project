from django.db import transaction
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from tasks.models import Category, Task

from .models import TelegramUser
from .utils import validate_telegram_token


class LinkTelegramView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        token = request.data.get("token")
        telegram_id = request.data.get("telegram_id")

        if not token or not telegram_id:
            return Response({"error": "Missing data"}, status=400)

        web_user_id = validate_telegram_token(token)
        if not web_user_id:
            return Response({"error": "Invalid or expired token"}, status=400)

        try:
            with transaction.atomic():
                tg_profile, created = TelegramUser.objects.get_or_create(
                    telegram_id=telegram_id, defaults={"user_id": web_user_id}
                )

                if not created:
                    old_auto_user = tg_profile.user
                    if old_auto_user.id != web_user_id:
                        # Переносим данные
                        Task.objects.filter(user=old_auto_user).update(
                            user_id=web_user_id
                        )
                        Category.objects.filter(user=old_auto_user).update(
                            user_id=web_user_id
                        )

                        # Удаляем временного юзера
                        if old_auto_user.username.startswith("tg_"):
                            old_auto_user.delete()

                        # Перевязываем
                        tg_profile.user_id = web_user_id
                        tg_profile.save()

            return Response({"status": "ok"})
        except Exception as e:
            return Response({"error": str(e)}, status=500)
