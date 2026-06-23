from django.conf import settings
from django.db import models

from apps.fields.models import Field


class Task(models.Model):
    PRIORITY_NORMAL = 'normal'
    PRIORITY_URGENT = 'urgent'

    STATUS_PENDING = 'pending'
    STATUS_ASSIGNED = 'assigned'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_COMPLETED = 'completed'
    STATUS_REJECTED = 'rejected'
    STATUS_CANCELLED = 'cancelled'

    PRIORITY_CHOICES = (
        (PRIORITY_NORMAL, '普通'),
        (PRIORITY_URGENT, '紧急'),
    )
    STATUS_CHOICES = (
        (STATUS_PENDING, 'Pending'),
        (STATUS_ASSIGNED, 'Assigned'),
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_IN_PROGRESS, 'In progress'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_REJECTED, 'Rejected'),
        (STATUS_CANCELLED, 'Cancelled'),
    )
    OPEN_STATUSES = (
        STATUS_PENDING,
        STATUS_ASSIGNED,
        STATUS_CONFIRMED,
        STATUS_IN_PROGRESS,
    )

    field = models.ForeignKey(
        Field,
        on_delete=models.PROTECT,
        related_name='tasks',
    )
    result_id = models.PositiveIntegerField(null=True, blank=True)
    pest_type = models.CharField(max_length=100)
    priority = models.CharField(max_length=16, choices=PRIORITY_CHOICES, default=PRIORITY_NORMAL)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    worker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='assigned_tasks',
        null=True,
        blank=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_tasks',
    )
    pesticide_name = models.CharField(max_length=100, blank=True, default='')
    treatment_requirement = models.TextField(blank=True, default='')
    deadline = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True, default='')
    version = models.IntegerField(default=0, verbose_name='版本号')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['field', 'pest_type', 'status']),
            models.Index(fields=['worker', 'status']),
        ]

    def __str__(self):
        return f'{self.field_id} {self.pest_type} {self.status}'
