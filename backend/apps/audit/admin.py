from django.contrib import admin

from .models import AuditRecord


@admin.register(AuditRecord)
class AuditRecordAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'record_type',
        'action_type',
        'actor_user',
        'target_type',
        'target_id',
        'created_at',
    )
    list_filter = ('record_type', 'action_type', 'created_at')
    search_fields = ('summary', 'target_label', 'actor_user__username')
