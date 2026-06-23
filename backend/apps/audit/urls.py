from django.urls import path

from .views import AuditRecordExportView, AuditRecordListView


urlpatterns = [
    path('audit-records/export', AuditRecordExportView.as_view(), name='audit-record-export'),
    path('audit-records', AuditRecordListView.as_view(), name='audit-records'),
]
