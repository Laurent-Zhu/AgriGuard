import re

from rest_framework import serializers

PHONE_PATTERN = re.compile(r'^1\d{10}$')
PHONE_VALIDATION_MESSAGE = '手机号必须为11位数字，且以1开头'
PASSWORD_MIN_LENGTH = 6
PASSWORD_MAX_LENGTH = 20
PASSWORD_PATTERN = re.compile(r'^[A-Za-z0-9]+$')
PASSWORD_VALIDATION_MESSAGE = (
    f'密码长度为{PASSWORD_MIN_LENGTH}-{PASSWORD_MAX_LENGTH}位，且只能包含字母或数字'
)


def normalize_phone(value):
    if value is None:
        return ''
    return str(value).strip()


def validate_phone(value):
    phone = normalize_phone(value)
    if not phone:
        return phone
    if not PHONE_PATTERN.fullmatch(phone):
        raise serializers.ValidationError(PHONE_VALIDATION_MESSAGE)
    return phone


def validate_password_strength(password, user=None):
    del user  # 兼容演示账号（如 123456），不使用 Django 内置强度校验
    password = str(password or '').strip()
    if not password:
        raise serializers.ValidationError('请输入密码')
    if len(password) < PASSWORD_MIN_LENGTH or len(password) > PASSWORD_MAX_LENGTH:
        raise serializers.ValidationError(PASSWORD_VALIDATION_MESSAGE)
    if not PASSWORD_PATTERN.fullmatch(password):
        raise serializers.ValidationError(PASSWORD_VALIDATION_MESSAGE)
    return password
