from django.conf import settings
from django.db import models


class AuditRecord(models.Model):
    RECORD_TYPE_OPERATION = 'operation'
    RECORD_TYPE_RECOMMENDATION = 'recommendation'
    RECORD_TYPE_CHOICES = (
        (RECORD_TYPE_OPERATION, 'Operation'),
        (RECORD_TYPE_RECOMMENDATION, 'Recommendation'),
    )

    ACTION_LOGIN = 'login'
    ACTION_LOGOUT = 'logout'
    ACTION_TASK_STATUS_CHANGE = 'task_status_change'
    ACTION_LOG_EXPORT = 'log_export'
    ACTION_ACCOUNT_CHANGE = 'account_change'
    ACTION_WORKER_RECOMMENDATION = 'worker_recommendation'
    ACTION_TYPE_CHOICES = (
        (ACTION_LOGIN, 'Login'),
        (ACTION_LOGOUT, 'Logout'),
        (ACTION_TASK_STATUS_CHANGE, 'Task status change'),
        (ACTION_LOG_EXPORT, 'Log export'),
        (ACTION_ACCOUNT_CHANGE, 'Account change'),
        (ACTION_WORKER_RECOMMENDATION, 'Worker recommendation'),
    )

    actor_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='audit_records',
    )
    record_type = models.CharField(max_length=32, choices=RECORD_TYPE_CHOICES)
    action_type = models.CharField(max_length=64, choices=ACTION_TYPE_CHOICES)
    target_type = models.CharField(max_length=64, blank=True, default='')
    target_id = models.PositiveIntegerField(null=True, blank=True)
    target_label = models.CharField(max_length=255, blank=True, default='')
    summary = models.CharField(max_length=255)
    detail = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ag_audit_record'
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['record_type', 'action_type', 'created_at']),
            models.Index(fields=['actor_user', 'created_at']),
        ]

    def __str__(self):
        return f'audit#{self.pk} {self.record_type}:{self.action_type}'
