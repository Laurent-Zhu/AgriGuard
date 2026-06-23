from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import serializers

from apps.tasks.models import Task
from apps.users.models import UserProfile
from .models import Worker


class WorkerSerializer(serializers.ModelSerializer):
    """工人档案序列化器
    - worker_id 为档案主键，用于工人档案 CRUD
    - user_id 为关联登录账号 ID，用于任务分配
    """
    worker_id = serializers.IntegerField(source='id', read_only=True)
    user_id = serializers.SerializerMethodField()
    username = serializers.CharField(required=False, allow_blank=False)
    password = serializers.CharField(required=False, allow_blank=False, write_only=True)
    role = serializers.SerializerMethodField()
    profile_status = serializers.SerializerMethodField()
    active_tasks = serializers.SerializerMethodField()

    class Meta:
        model = Worker
        fields = [
            'worker_id',
            'user_id',
            'username',
            'name',
            'skill_tags',
            'status',
            'area',
            'active_tasks',
            'role',
            'profile_status',
            'password',
        ]
        extra_kwargs = {
            'name': {'required': True, 'allow_blank': False},
            # 创建时在 validate() 中强制必填；更新场景保持兼容旧接口/测试
            'skill_tags': {'required': False},
            'status': {'required': False},
            'area': {'required': False, 'allow_blank': True},
        }

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['username'] = instance.user.username if instance.user_id else ''
        return data

    @staticmethod
    def get_user_id(obj):
        return obj.user_id

    @staticmethod
    def get_role(obj):
        profile = getattr(getattr(obj, 'user', None), 'profile', None)
        return profile.role if profile else ''

    @staticmethod
    def get_profile_status(obj):
        profile = getattr(getattr(obj, 'user', None), 'profile', None)
        return profile.status if profile else ''

    def validate_username(self, value):
        if self.instance is not None:
            return value
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError('用户名已存在')
        return value

    def validate_status(self, value):
        """校验 status 仅接受 idle / busy / offline"""
        valid_statuses = ['idle', 'busy', 'offline']
        if value not in valid_statuses:
            raise serializers.ValidationError(
                f"无效的状态值：{value}，仅支持 {', '.join(valid_statuses)}"
            )
        return value

    def validate_skill_tags(self, value):
        """校验 skill_tags 为列表；创建时要求非空"""
        if not isinstance(value, list):
            raise serializers.ValidationError("skill_tags 必须为列表格式")
        if self.instance is None and len(value) == 0:
            raise serializers.ValidationError("skill_tags 至少选择 1 项")
        return value

    def validate_area(self, value):
        text = (value or '').strip()
        if self.instance is None and not text:
            raise serializers.ValidationError('area 不能为空')
        return text

    def validate(self, attrs):
        if self.instance is None:
            if not attrs.get('username'):
                raise serializers.ValidationError({'username': '请输入登录账号'})
            if not attrs.get('password'):
                raise serializers.ValidationError({'password': '请输入初始密码'})
            if not (attrs.get('name') or '').strip():
                raise serializers.ValidationError({'name': '请输入姓名'})
            if not (attrs.get('status') or '').strip():
                raise serializers.ValidationError({'status': '请选择状态'})
            if not attrs.get('skill_tags'):
                raise serializers.ValidationError({'skill_tags': '至少选择 1 项'})
            if not (attrs.get('area') or '').strip():
                raise serializers.ValidationError({'area': '请输入服务区域'})
        else:
            attrs.pop('username', None)
            attrs.pop('password', None)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        username = validated_data.pop('username')
        password = validated_data.pop('password')
        name = validated_data.get('name')

        user = User.objects.create_user(
            username=username,
            password=password,
            is_active=True,
        )
        UserProfile.objects.create(
            user=user,
            name=name,
            role=UserProfile.ROLE_WORKER,
            status=UserProfile.STATUS_ACTIVE,
        )
        return Worker.objects.create(user=user, **validated_data)

    @transaction.atomic
    def update(self, instance, validated_data):
        worker = super().update(instance, validated_data)
        if worker.user_id:
            profile, _ = UserProfile.objects.get_or_create(
                user=worker.user,
                defaults={
                    'name': worker.name,
                    'role': UserProfile.ROLE_WORKER,
                    'status': UserProfile.STATUS_ACTIVE if worker.user.is_active else UserProfile.STATUS_DISABLED,
                },
            )
            changed_fields = []
            if profile.name != worker.name:
                profile.name = worker.name
                changed_fields.append('name')
            if profile.role != UserProfile.ROLE_WORKER:
                profile.role = UserProfile.ROLE_WORKER
                changed_fields.append('role')
            if changed_fields:
                changed_fields.append('updated_at')
                profile.save(update_fields=changed_fields)
        return worker

    def get_active_tasks(self, obj):
        if not obj.user_id:
            return 0
        return Task.objects.filter(
            worker_id=obj.user_id,
            status__in=Task.OPEN_STATUSES,
        ).count()


class WorkerAccountCreateSerializer(serializers.Serializer):
    username = serializers.CharField(required=True, allow_blank=False)
    password = serializers.CharField(required=True, allow_blank=False, write_only=True)

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError('用户名已存在')
        return value

    @transaction.atomic
    def create_for_worker(self, worker, validated_data):
        if worker.user_id:
            raise serializers.ValidationError({'worker': '该工人已有关联账号'})

        user = User.objects.create_user(
            username=validated_data['username'],
            password=validated_data['password'],
            is_active=True,
        )
        UserProfile.objects.create(
            user=user,
            name=worker.name,
            role=UserProfile.ROLE_WORKER,
            phone='',
            status=UserProfile.STATUS_ACTIVE,
        )
        worker.user = user
        worker.save(update_fields=['user', 'updated_at'])
        return worker
