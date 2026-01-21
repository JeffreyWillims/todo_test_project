from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CategoryViewSet,
    TaskCreateView,
    TaskDeleteView,
    TaskListView,
    TaskUpdateView,
    TaskViewSet,
)

# API Router
router = DefaultRouter()
router.register(r"tasks", TaskViewSet, basename="task")
router.register(r"categories", CategoryViewSet, basename="category")

urlpatterns = [
    # --- Web UI ---
    path("", TaskListView.as_view(), name="task_list"),
    path("task/new/", TaskCreateView.as_view(), name="task_create"),
    path("task/<str:pk>/update/", TaskUpdateView.as_view(), name="task_update"),
    path("task/<str:pk>/delete/", TaskDeleteView.as_view(), name="task_delete"),
    # --- API ---
    path("api/v1/", include(router.urls)),
]
