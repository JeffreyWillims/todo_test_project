import ulid
from django.core import validators
from django.db import models
from django.utils.deconstruct import deconstructible
from django.utils.translation import gettext_lazy as _


@deconstructible
class ULIDGenerator:
    """
    Класс-генератор для дефолтных значений.
    """

    def __call__(self):
        return str(ulid.new())


class ULIDField(models.CharField):
    """
    Кастомное поле для ULID.
    """

    description = _("ULID (Universally Unique Lexicographically Sortable Identifier)")

    def __init__(self, *args, **kwargs):
        kwargs["max_length"] = 26
        kwargs.setdefault("editable", False)
        super().__init__(*args, **kwargs)

        self.validators.append(
            validators.RegexValidator(
                regex=r"^[0123456789ABCDEFGHJKMNPQRSTVWXYZ]{26}$",
                message=_(
                    "Invalid ULID format. Must be 26 characters in Crockford Base32."
                ),
                code="invalid_ulid",
            )
        )

    def get_internal_type(self):
        return "CharField"

    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        try:
            return ulid.parse(value)
        except ValueError:
            return value

    def to_python(self, value):
        if isinstance(value, ulid.ULID):
            return value
        if value is None:
            return value
        try:
            return ulid.parse(value)
        except ValueError:
            return value

    def get_prep_value(self, value):
        if value is None:
            return None
        return str(value)

    # --- FIX START ---
    def run_validators(self, value):
        """
        Переопределяем запуск валидаторов.
        Django пытается вызвать len() у объекта ULID и падает.
        Мы подсовываем валидаторам строку.
        """
        if isinstance(value, ulid.ULID):
            value_str = str(value)
        else:
            value_str = value

        super().run_validators(value_str)

    # --- FIX END ---

    def formfield(self, **kwargs):
        return super().formfield(**kwargs)
