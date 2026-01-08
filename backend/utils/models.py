import ulid
from django.db import models

def generate_ulid():
    return str(ulid.new())

class UlidModel(models.Model):
    """
    Абстрактная модель, заменяющая стандартный ID на ULID.
    ULID сортируется по времени, что критично для производительности индексов.
    """
    id = models.CharField(
        primary_key=True,
        default=generate_ulid,
        max_length=26,
        editable=False
    )

    class Meta:
        abstract = True