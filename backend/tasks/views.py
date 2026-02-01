from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, ListView, UpdateView
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from .forms import TaskCreateForm, TaskUpdateForm
from .models import Category, Task
from .serializers import CategorySerializer, TaskSerializer


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class BaseUserViewSet(viewsets.ModelViewSet):
    """
    Базовый класс, обеспечивающий изоляцию данных между пользователями.
    """

    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        # Всегда фильтруем по текущему юзеру
        return self.queryset.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CategoryViewSet(BaseUserViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    lookup_field = "id"  # Или 'slug', если хотим URL вида /categories/work/


class TaskViewSet(BaseUserViewSet):
    # select_related - обязательно для избежания N+1 проблемы при Nested Serializer
    queryset = Task.objects.select_related("category").all()
    serializer_class = TaskSerializer

    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["status", "category"]

    @action(detail=False, methods=["get"])
    def overdue(self, request):
        """
        Возвращает список просроченных активных задач.
        URL: /api/tasks/overdue/
        """
        qs = self.get_queryset().filter(deadline_at__lt=timezone.now(), status="new")
        # Используем пагинацию даже в кастомных экшенах
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """
        Быстрое завершение задачи.
        URL: /api/tasks/{id}/complete/
        """
        task = self.get_object()
        task.status = "done"
        task.save()
        return Response({"status": "task marked as done"})


# --- WEB UI VIEWS ---


class TaskListView(LoginRequiredMixin, ListView):
    model = Task
    template_name = "tasks/task_list.html"  # Какой шаблон искать
    context_object_name = "tasks"  # Как назвать переменную в HTML
    ordering = ["-created_at"]

    def get_queryset(self):
        # Показываем только задачи ТЕКУЩЕГО пользователя
        return (
            Task.objects.filter(user=self.request.user)
            .select_related("category")
            .order_by("-created_at")
        )


class TaskCreateView(LoginRequiredMixin, CreateView):
    model = Task
    form_class = TaskCreateForm  # <--- ИСПОЛЬЗУЕМ ФОРМУ БЕЗ СТАТУСА
    success_url = reverse_lazy("task_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class TaskUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Task
    form_class = TaskUpdateForm  # <--- А ТУТ ФОРМУ СО СТАТУСОМ
    success_url = reverse_lazy("task_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def test_func(self):
        task = self.get_object()
        return self.request.user == task.user


class TaskDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Task
    success_url = reverse_lazy("task_list")
    template_name = "tasks/task_confirm_delete.html"

    def test_func(self):
        task = self.get_object()
        return self.request.user == task.user
