import os

from django.contrib.auth.models import User
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail

from apps.fields.models import Field
from apps.fields.selectors import validate_selectable_field
from apps.users.models import UserProfile
from apps.users.profile_utils import ensure_user_profile

from .models import Task
from .services.complete import ALLOWED_CONTENT_TYPES, ALLOWED_EXTENSIONS, MAX_PHOTO_BYTES


class DuplicateTaskError(serializers.ValidationError):
    default_code = 'duplicate_task'


def get_assignable_worker(worker_id):
    try:
        worker = User.objects.select_related('profile').get(id=worker_id)
    except User.DoesNotExist as exc:
        raise serializers.ValidationError('worker_id must belong to an active worker') from exc

    profile = getattr(worker, 'profile', None)
    if (
        not worker.is_active
        or profile is None
        or profile.role != UserProfile.ROLE_WORKER
        or profile.status != UserProfile.STATUS_ACTIVE
    ):
        raise serializers.ValidationError('worker_id must belong to an active worker')

    return worker


class TaskCreateSerializer(serializers.Serializer):
    field_id = serializers.IntegerField(required=True)
    result_id = serializers.IntegerField(required=False, allow_null=True)
    pest_type = serializers.CharField(required=True, allow_blank=False, max_length=100)
    priority = serializers.ChoiceField(
        choices=[choice[0] for choice in Task.PRIORITY_CHOICES],
        required=True,
    )
    worker_id = serializers.IntegerField(required=False, allow_null=True)
    pesticide_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    treatment_requirement = serializers.CharField(required=False, allow_blank=True)
    deadline = serializers.DateTimeField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True)

    def validate_field_id(self, value):
        return validate_selectable_field(value)

    def validate_worker_id(self, value):
        if value is None:
            return None
        return get_assignable_worker(value)

    def validate(self, attrs):
        field = attrs['field_id']
        pest_type = attrs['pest_type']

        if Task.objects.filter(
            field=field,
            pest_type=pest_type,
            status__in=Task.OPEN_STATUSES,
        ).exists():
            raise DuplicateTaskError('open task already exists for this field and pest_type')

        return attrs

    def create(self, validated_data):
        field = validated_data['field_id']
        worker = validated_data.get('worker_id')
        status = Task.STATUS_ASSIGNED if worker else Task.STATUS_PENDING

        return Task.objects.create(
            field=field,
            result_id=validated_data.get('result_id'),
            pest_type=validated_data['pest_type'],
            priority=validated_data['priority'],
            status=status,
            worker=worker,
            created_by=self.context['request'].user,
            pesticide_name=validated_data.get('pesticide_name', ''),
            treatment_requirement=validated_data.get('treatment_requirement', ''),
            deadline=validated_data.get('deadline'),
            note=validated_data.get('note', ''),
        )


class TaskSerializer(serializers.ModelSerializer):
    task_id = serializers.IntegerField(source='id', read_only=True)
    field = serializers.SerializerMethodField()
    worker = serializers.SerializerMethodField()
    create_time = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = Task
        fields = [
            'task_id',
            'field',
            'pest_type',
            'priority',
            'status',
            'worker',
            'create_time',
            'pesticide_name',
            'treatment_requirement',
            'deadline',
            'note',
            'version',
        ]
        read_only_fields = ['version']

    def get_field(self, obj):
        return {
            'field_id': obj.field_id,
            'field_name': obj.field.field_name,
        }

    def get_worker(self, obj):
        if obj.worker is None:
            return None

        profile = ensure_user_profile(obj.worker)
        return {
            'user_id': obj.worker_id,
            'name': profile.name if profile else (obj.worker.get_full_name() or obj.worker.username),
        }


class TaskListQuerySerializer(serializers.Serializer):
    """校验 GET /api/v1/tasks 的筛选与分页查询参数。"""

    STATUS_VALUES = frozenset(choice[0] for choice in Task.STATUS_CHOICES)
    PRIORITY_VALUES = frozenset(choice[0] for choice in Task.PRIORITY_CHOICES)

    status = serializers.CharField(required=False, allow_blank=True)
    worker_id = serializers.IntegerField(required=False, min_value=1)
    field_id = serializers.IntegerField(required=False, min_value=1)
    pest_type = serializers.CharField(required=False, allow_blank=True, max_length=100)
    priority = serializers.ChoiceField(
        choices=[choice[0] for choice in Task.PRIORITY_CHOICES],
        required=False,
    )
    start_date = serializers.DateTimeField(required=False)
    end_date = serializers.DateTimeField(required=False)
    page = serializers.IntegerField(required=False, default=1, min_value=1)
    page_size = serializers.IntegerField(required=False, default=20, min_value=1, max_value=100)

    def validate_status(self, value):
        if not value:
            return None
        parts = [s.strip() for s in value.split(',') if s.strip()]
        if not parts:
            return None
        invalid = [p for p in parts if p not in self.STATUS_VALUES]
        if invalid:
            raise serializers.ValidationError(
                f'invalid status value(s): {", ".join(invalid)}'
            )
        return parts

    def validate_page_size(self, value):
        return min(value, 100)


class RecommendWorkersQuerySerializer(serializers.Serializer):
    field_id = serializers.IntegerField(required=True, min_value=1)
    pest_type = serializers.CharField(required=False, allow_blank=True, max_length=100)
    task_id = serializers.IntegerField(required=False, min_value=1)
    limit = serializers.IntegerField(required=False, default=20, min_value=1, max_value=100)

    def validate_pest_type(self, value):
        if value and value.strip():
            return value.strip()
        return None

    def validate_limit(self, value):
        return min(value, 100)


class TaskStatusUpdateSerializer(serializers.Serializer):
    ACTION_CONFIRM = 'confirm'
    ACTION_REJECT = 'reject'
    ACTION_START = 'start'
    ACTION_COMPLETE = 'complete'
    ACTION_CANCEL = 'cancel'
    ACTION_REASSIGN = 'reassign'

    ACTION_CHOICES = (
        ACTION_CONFIRM,
        ACTION_REJECT,
        ACTION_START,
        ACTION_COMPLETE,
        ACTION_CANCEL,
        ACTION_REASSIGN,
    )

    action = serializers.ChoiceField(choices=ACTION_CHOICES, required=True)
    note = serializers.CharField(required=False, allow_blank=True, allow_null=False, max_length=500)
    version = serializers.IntegerField(required=True, min_value=0)
    worker_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)

    def validate(self, attrs):
        action = attrs['action']
        note = attrs.get('note', '').strip()

        if action == self.ACTION_REJECT and not note:
            raise serializers.ValidationError({'note': 'reject reason is required'})

        attrs['note'] = note
        return attrs


class WorkerTaskStatusPatchSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            Task.STATUS_CONFIRMED,
            Task.STATUS_REJECTED,
        ],
        required=True,
    )
    note = serializers.CharField(required=False, allow_blank=True, max_length=200, default='')

    def validate(self, attrs):
        if attrs['status'] == Task.STATUS_REJECTED and not attrs.get('note', '').strip():
            raise serializers.ValidationError({'note': 'reject reason is required'})
        attrs['note'] = attrs.get('note', '').strip()
        return attrs



class TaskCompleteSerializer(serializers.Serializer):
    action = serializers.CharField(required=True, allow_blank=False)
    drug_used = serializers.CharField(required=True, allow_blank=False, max_length=100)
    dosage_actual = serializers.CharField(required=True, allow_blank=False, max_length=50)
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)
    version = serializers.IntegerField(required=True)

    default_error_messages = {
        'photo_required': 'photos are required',
        'invalid_photos': 'photos must contain 1 to 5 files',
        'unsupported_media_type': 'Only jpg/jpeg/png images are supported',
        'file_too_large': 'Image exceeds size limit',
    }

    def validate_action(self, value):
        if value != TaskStatusUpdateSerializer.ACTION_COMPLETE:
            raise serializers.ValidationError('action must be complete')
        return value

    def validate(self, attrs):
        request = self.context.get('request')
        photos = request.FILES.getlist('photos') if request is not None else []

        if not photos:
            raise serializers.ValidationError({
                'photos': ErrorDetail(self.error_messages['photo_required'], code='photo_required'),
            })

        if not 1 <= len(photos) <= 5:
            raise serializers.ValidationError({
                'photos': ErrorDetail(self.error_messages['invalid_photos'], code='invalid_photos'),
            })

        for uploaded_file in photos:
            content_type = getattr(uploaded_file, 'content_type', '') or ''
            extension = os.path.splitext(getattr(uploaded_file, 'name', ''))[1].lower()

            if content_type not in ALLOWED_CONTENT_TYPES and extension not in ALLOWED_EXTENSIONS:
                raise serializers.ValidationError({
                    'photos': ErrorDetail(
                        self.error_messages['unsupported_media_type'],
                        code='unsupported_media_type',
                    ),
                })

            if uploaded_file.size > MAX_PHOTO_BYTES:
                raise serializers.ValidationError({
                    'photos': ErrorDetail(
                        self.error_messages['file_too_large'],
                        code='file_too_large',
                    ),
                })

        attrs['photos'] = photos
        return attrs
