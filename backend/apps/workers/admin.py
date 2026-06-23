from django.contrib import admin
from .models import Worker


@admin.register(Worker)
class WorkerAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'skill_tags', 'status', 'area', 'user', 'created_at']
    search_fields = ['name', 'area']
    list_filter = ['status']
    readonly_fields = ['created_at', 'updated_at']
