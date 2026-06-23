from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import serializers

from .models import UserProfile
from .profile_utils import delete_worker_archive, ensure_user_profile, ensure_worker_archive, sync_worker_archive
from .validators import validate_password_strength, validate_phone


class AdminUserSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    phone = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'name', 'role', 'phone', 'status']

    def get_profile(self, obj):
        return ensure_user_profile(obj)

    def get_name(self, obj):
        profile = self.get_profile(obj)
        return profile.name if profile else (obj.get_full_name() or obj.username)

    def get_role(self, obj):
        profile = self.get_profile(obj)
        if profile:
            return profile.role
        if obj.is_staff or obj.is_superuser:
            return UserProfile.ROLE_MANAGER
        return ''

    def get_phone(self, obj):
        profile = self.get_profile(obj)
        return profile.phone if profile else ''

    def get_status(self, obj):
        profile = self.get_profile(obj)
        if profile:
            return profile.status
        return UserProfile.STATUS_ACTIVE if obj.is_active else UserProfile.STATUS_DISABLED


class AdminUserDetailSerializer(AdminUserSerializer):
    is_active = serializers.BooleanField(read_only=True)
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'name',
            'role',
            'phone',
            'status',
            'is_active',
            'created_at',
            'updated_at',
        ]

    def get_created_at(self, obj):
        profile = self.get_profile(obj)
        return profile.created_at if profile else obj.date_joined

    def get_updated_at(self, obj):
        profile = self.get_profile(obj)
        return profile.updated_at if profile else obj.date_joined


class AdminUserRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(
        choices=[choice[0] for choice in UserProfile.ROLE_CHOICES],
        required=True,
        allow_blank=False,
    )


class AdminUserCreateSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(required=True, write_only=True)
    name = serializers.CharField(required=False, allow_blank=True)
    role = serializers.ChoiceField(
        choices=[choice[0] for choice in UserProfile.ROLE_CHOICES],
        required=True,
    )
    phone = serializers.CharField(required=False, allow_blank=True)

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError('用户名已存在')
        return value

    def validate_password(self, value):
        return validate_password_strength(value)

    def validate_phone(self, value):
        return validate_phone(value)

    def create(self, validated_data):
        with transaction.atomic():
            user = User.objects.create_user(
                username=validated_data['username'],
                password=validated_data['password'],
            )
            user.is_active = True
            user.save(update_fields=['is_active'])

            profile = UserProfile.objects.create(
                user=user,
                name=validated_data.get('name') or validated_data['username'],
                role=validated_data['role'],
                phone=validated_data.get('phone', ''),
                status=UserProfile.STATUS_ACTIVE,
            )
            ensure_worker_archive(user, profile=profile)
        return user


class AdminUserUpdateSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    name = serializers.CharField(required=True, allow_blank=False)
    role = serializers.ChoiceField(
        choices=[choice[0] for choice in UserProfile.ROLE_CHOICES],
        required=True,
    )
    phone = serializers.CharField(required=False, allow_blank=True)

    def __init__(self, *args, **kwargs):
        self.user_instance = kwargs.pop('user_instance', None)
        super().__init__(*args, **kwargs)

    def validate_username(self, value):
        queryset = User.objects.filter(username=value)
        if self.user_instance is not None:
            queryset = queryset.exclude(id=self.user_instance.id)
        if queryset.exists():
            raise serializers.ValidationError('用户名已存在')
        return value

    def validate_password(self, value):
        if not value:
            return value
        user = self.user_instance
        return validate_password_strength(value, user=user)

    def validate_phone(self, value):
        return validate_phone(value)

    @transaction.atomic
    def update(self, user, validated_data):
        profile = ensure_user_profile(user)
        previous_role = profile.role if profile is not None else None
        target_role = validated_data['role']

        user.username = validated_data['username']
        password = validated_data.get('password', '')
        if password:
            user.set_password(password)
        user.save()

        if profile is None:
            profile = UserProfile.objects.create(
                user=user,
                name=validated_data['name'],
                role=target_role,
                phone=validated_data.get('phone', ''),
                status=UserProfile.STATUS_ACTIVE if user.is_active else UserProfile.STATUS_DISABLED,
            )
        else:
            profile.name = validated_data['name']
            profile.phone = validated_data.get('phone', '')
            profile.role = target_role
            profile.save(update_fields=['name', 'phone', 'role', 'updated_at'])

        if target_role == UserProfile.ROLE_WORKER:
            sync_worker_archive(user, profile=profile)
        elif previous_role == UserProfile.ROLE_WORKER:
            delete_worker_archive(user)

        return user


class SelfProfileUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(required=True, allow_blank=False)
    phone = serializers.CharField(required=False, allow_blank=True)


class SelfPasswordUpdateSerializer(serializers.Serializer):
    current_password = serializers.CharField(required=True, allow_blank=False, write_only=True)
    new_password = serializers.CharField(required=True, allow_blank=False, write_only=True)

    def validate_current_password(self, value):
        user = self.context['user']
        if not user.check_password(value):
            raise serializers.ValidationError('当前密码错误')
        return value
