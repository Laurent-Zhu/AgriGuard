from django.urls import path

from .export_views import LogExportView
from .views import LogListView


urlpatterns = [
    path('logs', LogListView.as_view(), name='log-list'),
    path('logs/export', LogExportView.as_view(), name='log-export'),
]
