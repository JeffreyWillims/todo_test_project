from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils.text import slugify

from tasks.tasks import notify_new_task

from .models import Category, Task

User = get_user_model()


@receiver(post_save, sender=Task)
def task_post_save(sender, instance, created, **kwargs):
    """
    Если задача создана (created=True) -> отправляем уведомление в Telegram.
    """
    if created:
        # delay() передает задачу в Celery.
        # Мы передаем только ID (строкой), чтобы не было проблем с сериализацией.
        notify_new_task.delay(str(instance.id))


@receiver(post_save, sender=User)
def create_default_categories(sender, instance, created, **kwargs):
    if created:
        default_categories = ["Работа", "Дом", "Покупки", "Личное"]

        categories_to_create = [
            Category(
                name=name,
                user=instance,
                # allow_unicode=True сохраняет русские буквы
                slug=slugify(name, allow_unicode=True),
            )
            for name in default_categories
        ]

        Category.objects.bulk_create(categories_to_create)
