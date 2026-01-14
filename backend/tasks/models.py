from django.conf import settings
from django.db import models

from utils.models import UlidModel


class Category(UlidModel):
    name = models.CharField(max_length=100, verbose_name="Название")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="categories",
        verbose_name="Пользователь",
    )

    def __str__(self):
        return f"{self.name} ({self.user.username})"

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        unique_together = ["name", "user"]


class Task(UlidModel):
    STATUS_CHOICES = [
        ("new", "Новая"),
        ("done", "Выполнена"),
    ]

    title = models.CharField(max_length=255, verbose_name="Заголовок")
    description = models.TextField(blank=True, verbose_name="Описание")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tasks"
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
        verbose_name="Категория",
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="new")

    # Дата исполнения и дата создания для Celery
    deadline_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Срок исполнения"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    is_notification_sent = models.BooleanField(default=False)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = "Задача"
        verbose_name_plural = "Задачи"
        ordering = ["-created_at"]
