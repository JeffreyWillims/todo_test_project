from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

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
