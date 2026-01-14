import pytest
from rest_framework.test import APIClient

from tasks.models import Category


@pytest.fixture
def api_client():
    """Создает клиент для запросов к API"""
    return APIClient()


@pytest.fixture
def telegram_headers():
    """Заголовки для авторизации бота"""
    return {"HTTP_X_TELEGRAM_ID": "123456789"}


@pytest.fixture
def create_category(db, telegram_headers, api_client):
    """Фикстура-фабрика: создает категорию при вызове"""

    def make_category(name="Work"):
        # Сначала дергаем API, чтобы юзер создался (авторегистрация)
        api_client.get("/api/v1/tasks/", **telegram_headers)

        # Теперь достаем юзера через ORM
        from django.contrib.auth.models import User

        # Имя юзера генерируется как tg_123456789
        user = User.objects.get(username="tg_123456789")

        return Category.objects.create(name=name, user=user)

    return make_category
