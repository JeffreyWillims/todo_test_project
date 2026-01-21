from django.db import models

from .fields import ULIDField, ULIDGenerator


class UlidModel(models.Model):
    """
    Абстрактная модель.
    Использует ULID в качестве Primary Key.
    Дает сортируемость (по времени создания) "из коробки"
    без дополнительных индексов на created_at.
    """

    id = ULIDField(primary_key=True, default=ULIDGenerator(), editable=False)

    class Meta:
        abstract = True
