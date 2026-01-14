import os

from celery import Celery
from celery.schedules import crontab

# Указываем Django настройки
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")

# Читаем конфиг из settings.py, всё что начинается с CELERY_
app.config_from_object("django.conf:settings", namespace="CELERY")

# Автоматически находим tasks.py в приложениях
app.autodiscover_tasks()

# Настройка периодических задач (Beat)
app.conf.beat_schedule = {
    "check-deadlines-every-minute": {
        "task": "tasks.tasks.check_deadlines",
        "schedule": crontab(minute="*/1"),  # Запускать каждую минуту
    },
}
