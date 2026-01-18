import pytest
from django.contrib.auth.models import User

from tasks.models import Task
from users.models import TelegramUser


@pytest.mark.django_db
def test_auth_auto_registration(api_client, telegram_headers):
    """
    Проверяем авторегистрацию через Middleware
    """
    assert User.objects.count() == 0

    response = api_client.get("/api/v1/tasks/", **telegram_headers)
    assert response.status_code == 200

    assert User.objects.count() == 1
    user = User.objects.first()

    # Проверяем связь с профилем
    assert TelegramUser.objects.filter(user=user, telegram_id=123456789).exists()


@pytest.mark.django_db
def test_create_task_ulid(api_client, telegram_headers):
    """
    Проверяем создание задачи и формат ULID
    """
    payload = {"title": "Finish Pytest"}
    response = api_client.post(
        "/api/v1/tasks/", data=payload, format="json", **telegram_headers
    )

    assert response.status_code == 201
    data = response.json()

    # Проверка ULID (26 символов)
    assert len(data["id"]) == 26
    # Проверка в базе
    assert Task.objects.get(id=data["id"]).title == "Finish Pytest"
