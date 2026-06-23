from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError

from apps.workers.models import Worker

from .models import UserProfile


DEMO_PROFILE_DEFAULTS = {
    'farmer01': {
        'name': '\u5f20\u4e09',
        'role': UserProfile.ROLE_FARMER,
    },
    'manager01': {
        'name': '\u738b\u7ecf\u7406',
        'role': UserProfile.ROLE_MANAGER,
    },
    'worker01': {
        'name': '\u674e\u56db',
        'role': UserProfile.ROLE_WORKER,
    },
}


def get_user_profile(user):
    if not user or not getattr(user, 'pk', None):
        return None

    try:
        return user.profile
    except ObjectDoesNotExist:
        return None


def build_missing_profile_defaults(user):
    if not user or not getattr(user, 'pk', None):
        return None

    demo_defaults = DEMO_PROFILE_DEFAULTS.get(user.username)
    if demo_defaults is not None:
        return {
            'name': demo_defaults['name'],
            'role': demo_defaults['role'],
            'phone': '',
            'status': UserProfile.STATUS_ACTIVE if user.is_active else UserProfile.STATUS_DISABLED,
        }

    if user.is_staff or user.is_superuser:
        return {
            'name': user.get_full_name() or user.username,
            'role': UserProfile.ROLE_MANAGER,
            'phone': '',
            'status': UserProfile.STATUS_ACTIVE if user.is_active else UserProfile.STATUS_DISABLED,
        }

    return None


def ensure_user_profile(user):
    profile = get_user_profile(user)
    if profile is not None:
        return profile

    defaults = build_missing_profile_defaults(user)
    if defaults is None:
        return None

    try:
        return UserProfile.objects.create(user=user, **defaults)
    except IntegrityError:
        return get_user_profile(user)


def build_worker_archive_defaults(user, profile=None):
    if not user or not getattr(user, 'pk', None):
        return None

    profile = profile or get_user_profile(user)
    if profile is None or profile.role != UserProfile.ROLE_WORKER:
        return None

    return {
        'name': profile.name or user.username,
        'skill_tags': [],
        'area': '',
        'status': 'offline',
    }


def ensure_worker_archive(user, profile=None):
    defaults = build_worker_archive_defaults(user, profile=profile)
    if defaults is None:
        return None

    worker, _created = Worker.objects.get_or_create(
        user=user,
        defaults=defaults,
    )
    return worker


def sync_worker_archive(user, profile=None):
    worker = ensure_worker_archive(user, profile=profile)
    if worker is None:
        return None

    profile = profile or get_user_profile(user)
    expected_name = (profile.name if profile else '') or user.username
    changed_fields = []
    if worker.name != expected_name:
        worker.name = expected_name
        changed_fields.append('name')

    if changed_fields:
        changed_fields.append('updated_at')
        worker.save(update_fields=changed_fields)
    return worker


def restore_worker_on_user_enable(user, profile=None):
    """用户管理启用工人账号时，确保档案存在且可被任务指派。"""
    worker = sync_worker_archive(user, profile=profile)
    if worker is None:
        return None

    if worker.status == 'offline':
        worker.status = 'idle'
        worker.save(update_fields=['status', 'updated_at'])
    return worker


def delete_worker_archive(user):
    if not user or not getattr(user, 'pk', None):
        return 0

    deleted, _detail = Worker.objects.filter(user=user).delete()
    return deleted


def disable_worker_user(user):
    if not user or not getattr(user, 'pk', None):
        return False

    profile = get_user_profile(user)
    changed = False
    if user.is_active:
        user.is_active = False
        user.save(update_fields=['is_active'])
        changed = True
    if profile is not None and profile.status != UserProfile.STATUS_DISABLED:
        profile.status = UserProfile.STATUS_DISABLED
        profile.save(update_fields=['status', 'updated_at'])
        changed = True
    return changed
