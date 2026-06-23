from rest_framework.permissions import BasePermission

from .models import UserProfile
from .profile_utils import ensure_user_profile, get_user_profile


def is_disabled_user(user):
    profile = get_user_profile(user)
    return (not user.is_active) or (
        profile is not None and profile.status == UserProfile.STATUS_DISABLED
    )


def is_manager_user(user):
    if user.is_staff or user.is_superuser:
        return True

    profile = ensure_user_profile(user)
    return profile is not None and profile.role == UserProfile.ROLE_MANAGER


class IsActiveManager(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if is_disabled_user(user):
            return False
        return is_manager_user(user)
