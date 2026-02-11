from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from utils.models import UlidModel


class Category(UlidModel):
    name = models.CharField(max_length=100, verbose_name="Название")
    slug = models.SlugField(
        max_length=120,
        verbose_name="URL Slug",
        blank=True,
        allow_unicode=True,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="categories",
        verbose_name="Пользователь",
    )

    def save(self, *args, **kwargs):
        # Автогенерация слага, если его нет
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        # Уникальность имени и слага в рамках одного юзера
        unique_together = [["name", "user"], ["slug", "user"]]
        ordering = ["name"]


class Task(UlidModel):
    STATUS_CHOICES = [
        ("new", "Новая"),
        ("done", "Выполнена"),
    ]

    title = models.CharField(max_length=255, verbose_name="Заголовок")
    description = models.TextField(blank=True, verbose_name="Описание")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tasks",
        # db_index=True создается автоматически для FK
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
        verbose_name="Категория",
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default="new",
        db_index=True,  # Ускоряет фильтрацию по статусу
    )

    deadline_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Срок исполнения"
    )
    # created_at не нужен в Meta.ordering, т.к. ULID содержит время,
    # но поле полезно для аналитики.
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    is_notification_sent = models.BooleanField(default=False)

    def clean(self):
        # Валидация на уровне модели
        # Проверяем дедлайн ТОЛЬКО если это новая запись (self.pk is None)
        # Если задача уже есть в БД, разрешаем ей иметь старый дедлайн
        if self.pk is None and self.deadline_at and self.deadline_at < timezone.now():
            raise ValidationError({"deadline_at": "Дедлайн не может быть в прошлом."})

    def save(self, *args, **kwargs):
        self.full_clean()  # Принудительный вызов валидации перед сохранением
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = "Задача"
        verbose_name_plural = "Задачи"
        ordering = ["-id"]
        indexes = [
            # Индекс для Dashboard пользователя
            models.Index(fields=["user", "status", "deadline_at"]),
            # НОВЫЙ ИНДЕКС: Для Celery Dispatcher (поиск просроченных задач)
            # Ускоряет выборку задач, у которых:
            # 1. status='new'
            # 2. notification_sent=False
            # 3. Сортировка по deadline_at
            models.Index(
                fields=["status", "is_notification_sent", "deadline_at"],
                name="task_deadline_idx",
            ),
        ]

    @property
    def category_name(self) -> str:
        if self.category:
            return self.category.name
        return "Без категории"

    @property
    def is_overdue(self) -> bool:
        """Проверяет, прошел ли дедлайн для активной задачи"""
        if self.deadline_at and self.status == "new":
            return self.deadline_at < timezone.now()
        return False
