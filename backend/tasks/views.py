from rest_framework import viewsets, permissions
from .models import Task, Category
from .serializers import TaskSerializer, CategorySerializer


class BaseUserViewSet(viewsets.ModelViewSet):
    """Базовый вьюсет, который фильтрует данные только по текущему юзеру"""
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CategoryViewSet(BaseUserViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class TaskViewSet(BaseUserViewSet):
    queryset = Task.objects.select_related('category').all()
    serializer_class = TaskSerializer

    # Добавим фильтрацию для API (удобно для бота)
    filterset_fields = ['status', 'category']