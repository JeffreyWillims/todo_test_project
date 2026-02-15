import logging

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from users.models import TelegramUser
from utils.telegram import TelegramService

from .models import Task

logger = logging.getLogger(__name__)


@shared_task
def check_deadlines_dispatcher():
    """
    DISPATCHER (Легкая задача):
    Только находит ID задач и ставит их в очередь на обработку.
    """
    now = timezone.now()

    # Оптимизация: берем только ID
    expired_task_ids = Task.objects.filter(
        status="new", deadline_at__lte=now, is_notification_sent=False
    ).values_list("id", flat=True)

    if not expired_task_ids:
        return "No expired tasks."

    for task_id in expired_task_ids:
        # Преобразуем ULID в строку перед отправкой в Celery!
        send_deadline_notification.delay(str(task_id))

    return f"Dispatched {len(expired_task_ids)} notification tasks."


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
    rate_limit="10/s",
)
def send_deadline_notification(self, task_id):
    """
    WORKER (Тяжелая задача):
    Отправляет конкретное уведомление.
    """
    try:
        # Блокируем строку в БД, чтобы избежать Race Condition
        with transaction.atomic():
            # Разбиваем длинный запрос на несколько строк
            task = (
                Task.objects.select_for_update().select_related("user").get(id=task_id)
            )
            # Проверка идемпотентности
            if task.is_notification_sent:
                logger.info(f"Task {task_id} already processed.")
                return

            # --- ЛОГИКА ПОЛУЧЕНИЯ TELEGRAM ID ---
            telegram_id = None
            # 1. Поиск через related_name='telegram_profile'
            if hasattr(task.user, "telegram_profile"):
                telegram_id = task.user.telegram_profile.telegram_id
            # 2. Поиск через стандартное имя (TelegramUser -> telegramuser)
            elif hasattr(task.user, "telegramuser"):
                telegram_id = task.user.telegramuser.telegram_id
            # 3. Fallback: прямой атрибут (для тестов/моков)
            if not telegram_id:
                telegram_id = getattr(task.user, "telegram_id", None)
            # ------------------------------------

            if telegram_id:
                local_deadline = task.deadline_at.strftime("%Y-%m-%d %H:%M")
                message = (
                    f"🔥 <b>Дедлайн!</b>\n"
                    f"Задача: {task.title}\n"
                    f"Истекла: {local_deadline}"
                )
                TelegramService.send_message(telegram_id, message)
                logger.info(
                    f"Notification sent for task {task_id} to user {telegram_id}"
                )
            else:
                logger.warning(f"User {task.user.username} has no telegram_id linked.")

            # Обновляем статус
            task.is_notification_sent = True
            task.save(update_fields=["is_notification_sent"])

    except Task.DoesNotExist:
        logger.error(f"Task {task_id} not found.")
    except Exception as e:
        logger.error(f"Error processing task {task_id}: {e}")
        raise self.retry(exc=e)


@shared_task
def notify_new_task(task_id):
    """
    Отправляет уведомление в Telegram при создании задачи через сайт.
    """
    try:
        task = Task.objects.select_related("user").get(id=task_id)

        # Проверяем, привязан ли Telegram
        try:
            tg_user = TelegramUser.objects.get(user=task.user)
            chat_id = tg_user.telegram_id
        except TelegramUser.DoesNotExist:
            return "User has no Telegram linked. Skipping."

        # Формируем сообщение
        text = f"🆕 <b>Новая задача с сайта!</b>\n\n" f"📌 <b>{task.title}</b>\n"

        if task.category:
            text += f"📁 {task.category.name}\n"

        if task.deadline_at:
            local_deadline = task.deadline_at.strftime("%d.%m %H:%M")
            text += f"⏰ {local_deadline}"

        # Отправляем
        TelegramService.send_message(chat_id, text)
        return f"Notification sent to {chat_id}"

    except Task.DoesNotExist:
        return "Task not found"
    except Exception as e:
        logger.error(f"Error sending new task notification: {e}")
        return f"Error: {e}"
