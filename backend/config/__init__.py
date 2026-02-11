from .celery import app as celery_app

"""
Модуль конфигурации, который экспортирует Celery приложение.
"""

__all__ = ("celery_app",)  # Используем __all__ для контроля публичного API модуля
