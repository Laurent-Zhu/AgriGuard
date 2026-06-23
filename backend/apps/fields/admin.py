from django.contrib import admin
from .models import Field


@admin.register(Field)
class FieldAdmin(admin.ModelAdmin):
    list_display = ['id', 'field_name', 'crop_type', 'location', 'area_mu', 'created_at']
    search_fields = ['field_name', 'crop_type']
    list_filter = ['crop_type']
    readonly_fields = ['created_at', 'updated_at']
