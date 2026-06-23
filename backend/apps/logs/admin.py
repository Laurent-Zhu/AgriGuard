from django.contrib import admin

from .models import Log


@admin.register(Log)
class LogAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'task',
        'worker',
        'field',
        'pest_type',
        'operation_time',
        'created_at',
    )
    list_filter = ('pest_type', 'operation_time')
    search_fields = ('pest_type', 'drug_used', 'note', 'field__field_name', 'worker__name')
    readonly_fields = ('created_at', 'updated_at')
