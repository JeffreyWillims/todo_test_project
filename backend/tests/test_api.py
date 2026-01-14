import pytest
from django.contrib.auth.models import User

from tasks.models import Task


# Маркер говорит Pytest'у: "Этому тесту нужен доступ к БД"
@pytest.mark.django_db
def test_auth_auto_registration(api_client, telegram_headers):
    """
    Проверяем, что при первом запросе с заголовком X-Telegram-ID
    пользователь создается автоматически.
    """
    # 1. До запроса юзеров нет
    assert User.objects.count() == 0

    # 2. Делаем запрос
    response = api_client.get("/api/v1/tasks/", **telegram_headers)

    # 3. Проверяем ответ
    assert response.status_code == 200

    # 4. Проверяем БД
    assert User.objects.count() == 1
    user = User.objects.first()
    assert user.telegram_profile.telegram_id == 123456789


@pytest.mark.django_db
def test_create_task(api_client, telegram_headers):
    """
    Проверяем создание задачи через API.
    """
    payload = {"title": "Finish Pytest", "description": "Write cool tests"}

    # Отправляем POST
    response = api_client.post(
        "/api/v1/tasks/", data=payload, format="json", **telegram_headers
    )

    assert response.status_code == 201

    # Проверяем, что вернулся ULID (длина 26 символов)
    data = response.json()
    assert len(data["id"]) == 26
    assert data["title"] == "Finish Pytest"

    # Проверяем, что задача в базе
    assert Task.objects.count() == 1
    assert Task.objects.first().title == "Finish Pytest"
