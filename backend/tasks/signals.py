from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Task


@receiver(post_save, sender=Task)
def task_post_save(sender, instance, created, **kwargs):
    """
    Если задача создана и у неё есть дедлайн — планируем уведомление.
    """
    if created and instance.deadline_at:
        # Здесь должен быть вызов Celery task, например:
        # schedule_notification_task.delay(task_id=instance.id)
        pass
