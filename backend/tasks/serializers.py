from rest_framework import serializers

from .models import Category, Task


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]
        # User берем из request


class TaskSerializer(serializers.ModelSerializer):
    # Разворачиваем категорию для чтения, ID для записи
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "status",
            "category",
            "category_name",
            "deadline_at",
            "created_at",
        ]
        read_only_fields = ["created_at", "id"]
