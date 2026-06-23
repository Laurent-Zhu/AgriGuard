from django.urls import path

from .views import (
    RecommendWorkersView,
    TaskDetailView,
    TaskListCreateView,
    TaskStatusUpdateView,
)


urlpatterns = [
    # recommend-workers 必须放在 tasks/<int:id> 之前，避免路径参数误匹配
    path('tasks/recommend-workers', RecommendWorkersView.as_view(), name='task-recommend-workers'),
    path('tasks', TaskListCreateView.as_view(), name='task-list-create'),
    path('tasks/<int:id>', TaskDetailView.as_view(), name='task-detail'),
    path('tasks/<int:task_id>/status', TaskStatusUpdateView.as_view(), name='task-status-update'),
]
