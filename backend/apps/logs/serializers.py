from datetime import datetime

from django.utils import timezone
from rest_framework import serializers

from .models import Log


class LogListSerializer(serializers.ModelSerializer):
    log_id = serializers.IntegerField(source='id', read_only=True)
    task_id = serializers.IntegerField(read_only=True)
    field_name = serializers.CharField(source='field.field_name', read_only=True)
    worker_name = serializers.CharField(read_only=True)
    operation_time = serializers.DateTimeField(read_only=True)

    class Meta:
        model = Log
        fields = [
            'log_id',
            'task_id',
            'field_name',
            'worker_name',
            'pest_type',
            'drug_used',
            'dosage_actual',
            'photos',
            'operation_time',
            'note',
        ]


class LogQuerySerializer(serializers.Serializer):
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    field_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    worker_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    pest_type = serializers.CharField(required=False, allow_blank=True, max_length=100)
    page = serializers.IntegerField(required=False, default=1, min_value=1)
    page_size = serializers.IntegerField(required=False, default=20, min_value=1, max_value=100)

    def validate(self, attrs):
        start_date = attrs.get('start_date')
        end_date = attrs.get('end_date')

        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError('start_date must not be later than end_date')

        return attrs

    @staticmethod
    def parse_query_params(query_params):
        data = {}
        for field in (
            'start_date',
            'end_date',
            'field_id',
            'worker_id',
            'pest_type',
            'page',
            'page_size',
        ):
            raw_value = query_params.get(field)
            if raw_value in (None, ''):
                continue
            data[field] = raw_value

        serializer = LogQuerySerializer(data=data)
        if not serializer.is_valid():
            raise serializers.ValidationError(serializer.errors)
        return serializer.validated_data

    @staticmethod
    def operation_time_start(start_date):
        return timezone.make_aware(datetime.combine(start_date, datetime.min.time()))

    @staticmethod
    def operation_time_end(end_date):
        return timezone.make_aware(datetime.combine(end_date, datetime.max.time()))
