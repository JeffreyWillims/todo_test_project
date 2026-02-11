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
        # ⚠️ ВАЖНО: self.queryset должен быть определен в дочернем классе!
        return self.queryset.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CategoryViewSet(BaseUserViewSet):
    # Здесь queryset есть, поэтому категории работают
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    lookup_field = "id"


class TaskViewSet(BaseUserViewSet):
    # 🔥 ИСПРАВЛЕНИЕ: Возвращаем явное определение queryset
    # Без этого BaseUserViewSet упадет с ошибкой AttributeError
    queryset = Task.objects.all()

    serializer_class = TaskSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["status", "category"]

    def get_queryset(self):
        # 1. Получаем базовый QuerySet (с фильтрацией по юзеру из BaseUserViewSet)
        qs = super().get_queryset()

        # 2. Применяем оптимизации из сериализатора (select_related)
        serializer_class = self.get_serializer_class()
        if hasattr(serializer_class, "Meta"):
            meta = serializer_class.Meta
            if hasattr(meta, "select_related_fields"):
                qs = qs.select_related(*meta.select_related_fields)
            if hasattr(meta, "prefetch_related_fields"):
                qs = qs.prefetch_related(*meta.prefetch_related_fields)

        return qs

    @action(detail=False, methods=["get"])
    def overdue(self, request):
        qs = self.get_queryset().filter(deadline_at__lt=timezone.now(), status="new")
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        task = self.get_object()
        task.status = "done"
        task.save()
        return Response({"status": "task marked as done"})


# --- WEB UI VIEWS ---


class TaskListView(LoginRequiredMixin, ListView):
    model = Task
    template_name = "tasks/task_list.html"
    context_object_name = "tasks"
    ordering = ["-created_at"]

    def get_queryset(self):
        return (
            Task.objects.filter(user=self.request.user)
            .select_related("category")
            .order_by("-created_at")
        )


class TaskCreateView(LoginRequiredMixin, CreateView):
    model = Task
    form_class = TaskCreateForm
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
    form_class = TaskUpdateForm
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
