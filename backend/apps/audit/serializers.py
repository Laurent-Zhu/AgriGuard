from datetime import datetime

from django.utils import timezone
from rest_framework import serializers

from apps.users.profile_utils import get_user_profile

from .models import AuditRecord


class AuditRecordListSerializer(serializers.ModelSerializer):
    record_id = serializers.IntegerField(source='id', read_only=True)
    actor = serializers.SerializerMethodField()
    target = serializers.SerializerMethodField()

    class Meta:
        model = AuditRecord
        fields = [
            'record_id',
            'record_type',
            'action_type',
            'actor',
            'target',
            'summary',
            'detail',
            'created_at',
        ]

    def get_actor(self, obj):
        if obj.actor_user is None:
            return None

        profile = get_user_profile(obj.actor_user)
        return {
            'user_id': obj.actor_user_id,
            'username': obj.actor_user.username,
            'name': profile.name if profile else (obj.actor_user.get_full_name() or obj.actor_user.username),
            'role': profile.role if profile else '',
        }

    def get_target(self, obj):
        return {
            'type': obj.target_type,
            'id': obj.target_id,
            'label': obj.target_label,
        }


class AuditRecordQuerySerializer(serializers.Serializer):
    RECORD_TYPES = frozenset(choice[0] for choice in AuditRecord.RECORD_TYPE_CHOICES)
    ACTION_TYPES = frozenset(choice[0] for choice in AuditRecord.ACTION_TYPE_CHOICES)

    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    record_type = serializers.CharField(required=False, allow_blank=True, max_length=32)
    action_type = serializers.CharField(required=False, allow_blank=True, max_length=64)
    page = serializers.IntegerField(required=False, default=1, min_value=1)
    page_size = serializers.IntegerField(required=False, default=20, min_value=1, max_value=100)

    def validate_record_type(self, value):
        if not value:
            return None
        if value not in self.RECORD_TYPES:
            raise serializers.ValidationError(f'invalid record_type "{value}"')
        return value

    def validate_action_type(self, value):
        if not value:
            return None
        if value not in self.ACTION_TYPES:
            raise serializers.ValidationError(f'invalid action_type "{value}"')
        return value

    def validate(self, attrs):
        start_date = attrs.get('start_date')
        end_date = attrs.get('end_date')
        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError('start_date must not be later than end_date')
        return attrs

    @staticmethod
    def parse_query_params(query_params):
        data = {}
        for field in ('start_date', 'end_date', 'record_type', 'action_type', 'page', 'page_size'):
            raw_value = query_params.get(field)
            if raw_value in (None, ''):
                continue
            data[field] = raw_value

        serializer = AuditRecordQuerySerializer(data=data)
        if not serializer.is_valid():
            raise serializers.ValidationError(serializer.errors)
        return serializer.validated_data

    @staticmethod
    def start_of_day(date_value):
        return timezone.make_aware(datetime.combine(date_value, datetime.min.time()))

    @staticmethod
    def end_of_day(date_value):
        return timezone.make_aware(datetime.combine(date_value, datetime.max.time()))
