from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    ROLE_FARMER = 'farmer'
    ROLE_MANAGER = 'manager'
    ROLE_WORKER = 'worker'
    STATUS_ACTIVE = 'active'
    STATUS_DISABLED = 'disabled'

    ROLE_CHOICES = (
        (ROLE_FARMER, 'Farmer'),
        (ROLE_MANAGER, 'Manager'),
        (ROLE_WORKER, 'Worker'),
    )
    STATUS_CHOICES = (
        (STATUS_ACTIVE, 'Active'),
        (STATUS_DISABLED, 'Disabled'),
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    name = models.CharField(max_length=64)
    role = models.CharField(max_length=16, choices=ROLE_CHOICES)
    phone = models.CharField(max_length=20, blank=True, default='')
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=models.Q(role__in=['farmer', 'manager', 'worker']),
                name='users_profile_role_valid',
            ),
            models.CheckConstraint(
                check=models.Q(status__in=['active', 'disabled']),
                name='users_profile_status_valid',
            ),
        ]

    def __str__(self):
        return f'{self.name} ({self.role})'
