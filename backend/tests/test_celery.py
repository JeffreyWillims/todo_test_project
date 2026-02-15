from datetime import timedelta

import pytest
from django.utils import timezone

from tasks.models import Task
from tasks.tasks import check_deadlines_dispatcher, send_deadline_notification


@pytest.mark.django_db
def test_dispatcher_finds_tasks(user_with_telegram, mocker):
    """
    Проверяем, что диспетчер находит задачи и вызывает delay.
    """
    # 1. Подготовка данных
    # Создаем объект в памяти (не сохраняя в БД)
    task = Task(
        title="Expired Task",
        user=user_with_telegram,
        status="new",
        deadline_at=timezone.now() - timedelta(minutes=10),
        is_notification_sent=False,
    )

    # Используем bulk_create, чтобы обойти метод save() и full_clean()
    # Так как валидатор запрещает создавать задачи в прошлом, а нам для теста нужно именно это.
    Task.objects.bulk_create([task])

    # Получаем созданный объект обратно (чтобы у него точно подтянулся ID)
    task = Task.objects.get(title="Expired Task")

    # Мокаем Celery
    mock_delay = mocker.patch("tasks.tasks.send_deadline_notification.delay")

    # Действие
    check_deadlines_dispatcher()

    # Проверка
    assert mock_delay.called
    mock_delay.assert_called_with(task.id)


@pytest.mark.django_db
def test_worker_sends_notification(user_with_telegram, mocker):
    """
    Проверяем, что воркер вызывает сервис отправки и обновляет БД.
    """
    # Подготовка
    mock_send = mocker.patch(
        "utils.telegram.TelegramService.send_message", return_value=True
    )

    task = Task(
        title="Worker Test Task",  # Другое имя для уникальности
        user=user_with_telegram,
        status="new",
        deadline_at=timezone.now() - timedelta(minutes=10),
        is_notification_sent=False,
    )
    # Тот же хак с bulk_create
    Task.objects.bulk_create([task])
    task = Task.objects.get(title="Worker Test Task")

    # Действие
    send_deadline_notification(task.id)

    # Проверки
    mock_send.assert_called_once()

    task.refresh_from_db()
    assert task.is_notification_sent is True
