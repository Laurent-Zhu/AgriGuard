from django.contrib import admin

from .models import Treatment


@admin.register(Treatment)
class TreatmentAdmin(admin.ModelAdmin):
    list_display = (
        "treatment_id",
        "pest_type",
        "recommended_drug",
        "is_active",
        "updated_at",
    )
    list_filter = ("is_active",)
    search_fields = ("pest_type", "recommended_drug")
