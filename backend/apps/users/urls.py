from django.urls import path

from .views import (
    AdminUserDetailUpdateView,
    AdminUserDisableView,
    AdminUserEnableView,
    AdminUserListCreateView,
    AdminUserRoleView,
    LoginView,
    LogoutView,
    MePasswordView,
    MeView,
    TaskLoginView,
)


urlpatterns = [
    path('auth/login', LoginView.as_view(), name='auth-login'),
    path('auth/login/', TaskLoginView.as_view(), name='task-auth-login'),
    path('auth/logout', LogoutView.as_view(), name='auth-logout'),
    path('auth/me', MeView.as_view(), name='auth-me'),
    path('auth/me/password', MePasswordView.as_view(), name='auth-me-password'),
    path('admin/users/', AdminUserListCreateView.as_view(), name='admin-users'),
    path('admin/users/<int:id>/', AdminUserDetailUpdateView.as_view(), name='admin-user-detail'),
    path('admin/users/<int:id>/disable/', AdminUserDisableView.as_view(), name='admin-user-disable'),
    path('admin/users/<int:id>/enable/', AdminUserEnableView.as_view(), name='admin-user-enable'),
    path('admin/users/<int:id>/role/', AdminUserRoleView.as_view(), name='admin-user-role'),
]
