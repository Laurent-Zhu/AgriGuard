from rest_framework import serializers

from .models import Field


class FieldSerializer(serializers.ModelSerializer):
    field_id = serializers.IntegerField(source='id', read_only=True)
    task_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Field
        fields = ['field_id', 'field_name', 'crop_type', 'location', 'area_mu', 'status', 'task_count']
        read_only_fields = ['status']
        extra_kwargs = {
            'field_name': {'required': True, 'allow_blank': False},
            'crop_type': {'required': False, 'allow_blank': True},
            'location': {'required': False, 'allow_blank': True},
            'area_mu': {'required': False},
        }
