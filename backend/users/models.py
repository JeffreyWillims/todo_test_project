from django.db import models
from django.contrib.auth.models import User


class TelegramUser(models.Model):
    """
    Связка стандартного User'а Django и Telegram ID.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='telegram_profile'
    )
    telegram_id = models.BigIntegerField(
        unique=True,
        verbose_name="Telegram ID"
    )
    username = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        verbose_name="Telegram Username"
    )

    def __str__(self):
        return f"TG: {self.telegram_id} -> {self.user.username}"

    class Meta:
        verbose_name = "Telegram Пользователь"
        verbose_name_plural = "Telegram Пользователи"