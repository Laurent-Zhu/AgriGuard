from rest_framework import serializers

from .models import Field


def validate_selectable_field(field_id):
    try:
        field = Field.objects.get(pk=field_id)
    except Field.DoesNotExist as exc:
        raise serializers.ValidationError('field_id does not exist') from exc
    if field.status != Field.STATUS_ACTIVE:
        raise serializers.ValidationError('地块已停用，无法选择')
    return field
