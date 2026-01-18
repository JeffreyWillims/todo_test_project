import os

from celery import Celery
from celery.schedules import crontab
from django.conf import settings

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# PRODUCTION SETTINGS
app.conf.update(
    # Таймзона должна совпадать с Django
    timezone=settings.TIME_ZONE,
    # Если воркер упадет во время выполнения, задача вернется в очередь
    task_acks_late=True,
    # Если воркер потерян, реджектим задачу
    task_reject_on_worker_lost=True,
    # Оптимизация: воркер берет по 1 задаче, чтобы не копить "тяжелые" задачи
    worker_prefetch_multiplier=1,
)

app.conf.beat_schedule = {
    "check-deadlines-every-minute": {
        "task": "tasks.tasks.check_deadlines_dispatcher",
        "schedule": crontab(minute="*/1"),
    },
}
