import logging
import os

from celery import Celery
from celery.schedules import crontab
from django.conf import settings

# Настройка окружения
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Настройка логгера
logger = logging.getLogger(__name__)

# Инициализируем приложение
app = Celery("config")

# Загрузка конфигурации settings
# namespace="Celery" означает, что settings начинаются с CELERY
app.config_from_object("django.conf:settings", namespace="CELERY")

# Авто-обнаружение задач 0(n) при старте
app.autodiscover_tasks()

# ---
# Настройки для High-Load
# ---

app.conf.update(
    # --- Основные настройки ---
    timezone=settings.TIME_ZONE,
    enable_utc=True,
    # --- Надежность (Reliability) ---
    # Late Ack: Задача считается выполненной только ПОСЛЕ завершения функции.
    # Если воркер упадет (OOM Killer, Power loss), задача вернется в очередь.
    task_acks_late=True,
    # Если соединение с брокером (Redis) потеряно, немедленно отменяем задачу,
    # чтобы её подхватил другой воркер.
    task_reject_on_worker_lost=True,
    # --- Производительность (Performance & GIL) ---
    # Prefetch=1: Воркер берет ровно 1 задачу. Это идеально для задач разной длительности. # noqa
    # (отправка в Telegram может занять 0.1с или 5с). Не дает "забить" воркер легкими задачами, # noqa
    # пока тяжелая висит.
    worker_prefetch_multiplier=1,
    # Оптимизация памяти (Memory Leaks Protection)
    # Python не идеально чистит память. Перезапускаем дочерний процесс воркера
    # каждые 1000 задач, чтобы сбросить "мусор" в RAM.
    worker_max_tasks_per_child=1000,
    # Лимит памяти на процесс (например, 250Мб). Если превысит - рестарт.
    # (Требует установки psutil: pip install psutil)
    # worker_max_memory_per_child=250000,
    # --- Тайм-ауты (Deadlocks Prevention) ---
    # Soft Limit: Кидает Exception в задачу, давая ей шанс корректно завершиться (закрыть файлы/соединения) # noqa
    task_soft_time_limit=60,  # 1 минута
    # Hard Limit: Жестко убивает процесс (SIGKILL), если Soft не помог. Спасает от вечных зависаний. # noqa
    task_time_limit=120,  # 2 минуты
    # --- Безопасность (Security) ---
    # Используем только JSON. Pickle небезопасен (RCE уязвимости).
    accept_content=["json"],
    task_serializer="json",
    result_serializer="json",
    # --- Соединение (Connection) ---
    # Новая настройка для Celery 6.0+, обязательна для стабильности
    broker_connection_retry_on_startup=True,
)

# -----------------------------------------------------------------------------
# 6. Планировщик (Celery Beat)
# -----------------------------------------------------------------------------

app.conf.beat_schedule = {
    # Задача-диспетчер (Dispatcher Pattern)
    # Она легкая, выполняется быстро, только ставит ID задач в очередь.
    "check-deadlines-every-minute": {
        "task": "tasks.tasks.check_deadlines_dispatcher",
        "schedule": crontab(minute="*/1"),
        "options": {
            # Если Beat "затупил" и пропустил минуту, не запускать старую задачу,
            # а сразу ждать следующую. Избегает лавины задач.
            "expires": 30,
        },
    },
}


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f"Request: {self.request!r}")
