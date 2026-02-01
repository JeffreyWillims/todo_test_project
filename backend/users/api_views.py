from django.db import transaction
from rest_framework.permissions import AllowAny, IsAuthenticated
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


class OAuthLinkView(APIView):
    """
    Привязывает Telegram ID к текущему пользователю (OAuth).
    Использует стратегию "Delete-then-Create" для гарантии уникальности.
    """

    permission_classes = [IsAuthenticated]  # Только с токеном

    def post(self, request):
        telegram_id = request.data.get("telegram_id")

        if not telegram_id:
            return Response({"error": "Missing telegram_id"}, status=400)

        print(
            f"🔗 OAuth Link Request: User {request.user.username} -> TG {telegram_id}"
        )

        try:
            with transaction.atomic():
                # ШАГ 1: Освобождаем Telegram ID (если он занят кем-то другим)
                occupied_link = TelegramUser.objects.filter(
                    telegram_id=telegram_id
                ).first()

                if occupied_link:
                    print(
                        f"⚠️ Telegram ID {telegram_id} is occupied by "
                        f"{occupied_link.user.username}. Deleting old link."
                    )
                    old_user = occupied_link.user
                    occupied_link.delete()  # Удаляем связь

                    # Если это был временный авто-юзер, удаляем и его самого
                    if old_user.username.startswith("tg_"):
                        old_user.delete()

                TelegramUser.objects.filter(user=request.user).delete()

                TelegramUser.objects.create(user=request.user, telegram_id=telegram_id)
                print(
                    f"✅ Successfully linked {request.user.username} to {telegram_id}"
                )

            return Response({"status": "linked"})

        except Exception as e:
            # Важно: этот принт появится в логах docker compose logs -f backend
            print(f"❌ CRITICAL LINK ERROR: {e}")
            return Response({"error": str(e)}, status=500)
