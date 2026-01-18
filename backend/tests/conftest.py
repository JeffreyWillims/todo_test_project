import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from tasks.models import Category
from users.models import TelegramUser


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def telegram_headers():
    """Заголовки для авторизации через Middleware"""
    return {"HTTP_X_TELEGRAM_ID": "123456789"}


@pytest.fixture
def user_with_telegram(db):
    """Фикстура создающая юзера с привязанным Telegram ID"""
    user = User.objects.create_user(username="test_tg_user", email="test@test.com")
    TelegramUser.objects.create(user=user, telegram_id=123456789)
    return user


@pytest.fixture
def create_category(db, user_with_telegram):
    """Фабрика категорий"""

    def make_category(name="Work"):
        return Category.objects.create(name=name, user=user_with_telegram)

    return make_category
