from django.utils import timezone
from rest_framework import serializers

from .models import Category, Task


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]
        read_only_fields = ["slug"]  # Slug генерируется автоматически


class TaskSerializer(serializers.ModelSerializer):
    # Nested Serializer для чтения (JSON с данными категории)
    category = CategorySerializer(read_only=True)
    # PrimaryKey для записи (принимаем ID категории)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source="category",
        write_only=True,
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "status",
            "category",  # Объект (Read)
            "category_id",  # ID (Write)
            "deadline_at",
            "created_at",
        ]
        select_related_fields = ["category"]  # Кастомный атрибут
        prefetch_related_fields = []  # Для ManyToMany
        read_only_fields = ["created_at", "id"]
        extra_kwargs = {
            "title": {"help_text": "Краткая суть задачи (до 255 символов)"},
            "deadline_at": {"help_text": "ISO 8601 формат. Должен быть в будущем."},
        }

    def validate_deadline_at(self, value):
        if value and value < timezone.now():
            raise serializers.ValidationError("Дедлайн должен быть в будущем!")
        return value

    def validate_category_id(self, value):
        # Проверяем, что юзер не пытается привязать категорию чужого юзера
        user = self.context["request"].user
        if value and value.user != user:
            raise serializers.ValidationError(
                "Категория не найдена или принадлежит другому пользователю."
            )
        return value
