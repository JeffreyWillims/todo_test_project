from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from tasks.models import Task
from tasks.tasks import check_deadlines
from users.models import TelegramUser


@pytest.mark.django_db
def test_check_deadlines_logic():
    """
    Проверяем, что функция находит просроченные задачи.
    """
    # 1. Создаем юзера вручную (так быстрее чем через API)
    user = User.objects.create(username="test_user")
    TelegramUser.objects.create(user=user, telegram_id=999)

    # 2. Создаем просроченную задачу (дедлайн был час назад)
    expired_task = Task.objects.create(
        user=user,
        title="Expired Task",
        deadline_at=timezone.now() - timedelta(hours=1),
        is_notification_sent=False,
    )

    # 3. Создаем задачу в будущем (не должна попасть)
    future_task = Task.objects.create(
        user=user,
        title="Future Task",
        deadline_at=timezone.now() + timedelta(hours=1),
        is_notification_sent=False,
    )

    # 4. Запускаем функцию проверки (как будто это сделал Celery)
    result = check_deadlines()

    # 5. Проверяем результаты
    # Функция должна вернуть строку "Processed 1 expired tasks."
    assert "Processed 1" in result

    # Просроченная задача должна получить флаг отправки
    expired_task.refresh_from_db()
    assert expired_task.is_notification_sent is True

    # Будущая задача не должна измениться
    future_task.refresh_from_db()
    assert future_task.is_notification_sent is False
