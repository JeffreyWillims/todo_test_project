from django.contrib import admin

from .models import Category, Task


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "id")
    search_fields = ("name", "user__username")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "category", "status", "deadline_at", "created_at")
    list_filter = ("status", "created_at", "category")
    search_fields = ("title", "description")
    readonly_fields = ("created_at", "id")

    # Оптимизация запросов чтобы админка не тормозила
    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user", "category")
