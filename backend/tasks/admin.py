from django.contrib import admin

from .models import Category, Task


# Inline позволяет редактировать задачи внутри страницы категории
class TaskInline(admin.TabularInline):
    model = Task
    fields = ("title", "status", "deadline_at")
    readonly_fields = ("created_at",)
    extra = 0
    show_change_link = True


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "user", "id")
    search_fields = ("name", "user__username", "user__email")
    # Предотвращает загрузку всех юзеров в dropdown
    raw_id_fields = ("user",)
    inlines = [TaskInline]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "category", "status", "deadline_at", "created_at")
    list_filter = ("status", "created_at", "category")
    search_fields = (
        "title",
        "description",
        "id",
    )  # id (ULID) строковый, поиск работает отлично
    readonly_fields = ("created_at", "id")

    # Critical optimization for HighLoad:
    raw_id_fields = ("user", "category")

    actions = ["make_done"]

    def get_queryset(self, request):
        # Оптимизация запросов админки (Join таблиц)
        return super().get_queryset(request).select_related("user", "category")

    @admin.action(description="Отметить выбранные задачи как выполненные")
    def make_done(self, request, queryset):
        # update() эффективнее loop'а, так как делает 1 SQL запрос
        updated = queryset.update(status="done")
        self.message_user(request, f"{updated} задач отмечено выполненными.")
