from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from tasks.models import Category

User = get_user_model()


class Command(BaseCommand):
    help = "Создает дефолтные категории для всех пользователей, у которых их нет"

    def handle(self, *args, **options):
        users = User.objects.all()
        defaults = ["Работа", "Дом", "Покупки", "Личное"]
        count = 0

        for user in users:
            for cat_name in defaults:
                # get_or_create предотвращает дубликаты
                obj, created = Category.objects.get_or_create(user=user, name=cat_name)
                if created:
                    count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Успешно создано {count} категорий для {users.count()} пользователей."
            )
        )
