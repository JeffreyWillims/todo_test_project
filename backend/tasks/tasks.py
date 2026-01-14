import logging

from celery import shared_task
from django.utils import timezone

from .models import Task

logger = logging.getLogger(__name__)


@shared_task
def check_deadlines():
    """
    Проверяет задачи, у которых наступил дедлайн, и они еще не выполнены.
    """
    now = timezone.now()  # Учитывает America/Adak из settings.py

    # Ищем задачи:
    # 1. Не выполненные (status='new')
    # 2. Дедлайн прошел (deadline_at <= now)
    # 3. Уведомление еще не отправлено (is_notification_sent=False)
    expired_tasks = Task.objects.filter(
        status="new", deadline_at__lte=now, is_notification_sent=False
    ).select_related("user")

    if not expired_tasks.exists():
        return "No expired tasks found."

    count = 0
    for task in expired_tasks:
        # В реальном проекте тут отправка в Telegram через бота
        # Мы пока сымитируем логгирование, позже подключим реальную отправку
        logger.info(
            f"DEADLINE ALERT: Task '{task.title}' "
            f"for user {task.user.username} expired at {task.deadline_at}"
        )

        # Помечаем, что отправили, чтобы не спамить каждую минуту
        task.is_notification_sent = True
        task.save(update_fields=["is_notification_sent"])
        count += 1

    return f"Processed {count} expired tasks."
