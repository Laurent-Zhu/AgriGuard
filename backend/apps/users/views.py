from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import exceptions, permissions, status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit import services as audit_service

from .models import UserProfile
from .permissions import IsActiveManager, is_disabled_user
from .profile_utils import (
    delete_worker_archive,
    ensure_user_profile,
    get_user_profile,
    restore_worker_on_user_enable,
    sync_worker_archive,
)
from .serializers import (
    AdminUserCreateSerializer,
    AdminUserDetailSerializer,
    AdminUserRoleSerializer,
    AdminUserSerializer,
    AdminUserUpdateSerializer,
    SelfPasswordUpdateSerializer,
    SelfProfileUpdateSerializer,
)


ACCESS_TOKEN_EXPIRES_IN = 7200


def legacy_response(code='OK', message='success', data=None, http_status=200):
    return Response(
        {
            'code': code,
            'message': message,
            'data': data,
        },
        status=http_status,
    )


def task_response(code=0, message='success', data=None, http_status=status.HTTP_200_OK):
    return Response(
        {
            'code': code,
            'message': message,
            'data': data,
        },
        status=http_status,
    )


def unauthorized_response():
    return legacy_response(
        code='UNAUTHORIZED',
        message='请先登录',
        data=None,
        http_status=401,
    )


def profile_name(user, profile):
    if profile:
        return profile.name
    return user.get_full_name() or user.username


def profile_role(user, profile):
    if profile:
        return profile.role
    if user.is_staff or user.is_superuser:
        return UserProfile.ROLE_MANAGER
    return ''


def make_access_token(user):
    refresh = RefreshToken.for_user(user)
    return str(refresh.access_token)


def disabled_credentials_user(username, password):
    if not username or not password:
        return None

    try:
        user = User.objects.get(username=username)
    except User.DoesNotExist:
        return None

    if user.check_password(password) and is_disabled_user(user):
        return user
    return None


def serializer_error_message(serializer):
    for field, errors in serializer.errors.items():
        if errors:
            return f'{field}: {errors[0]}'
    return '请求参数错误'


class TaskAPIView(APIView):
    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if response is None:
            return response

        if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
            message = str(response.data.get('detail', '未登录或 token 无效'))
            response.data = {'code': 401, 'message': message, 'data': None}
        elif isinstance(exc, PermissionDenied):
            response.data = {'code': 403, 'message': '无权限访问', 'data': None}
        return response


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(request, username=username, password=password)

        if user is None:
            if disabled_credentials_user(username, password):
                return legacy_response(
                    code='USER_DISABLED',
                    message='用户已停用',
                    data=None,
                    http_status=403,
                )
            return legacy_response(
                code='INVALID_CREDENTIALS',
                message='账号或密码错误',
                data=None,
                http_status=401,
            )

        profile = ensure_user_profile(user)
        if is_disabled_user(user):
            return legacy_response(
                code='USER_DISABLED',
                message='用户已停用',
                data=None,
                http_status=403,
            )

        access_token = make_access_token(user)
        audit_service.log_login(user, login_entry='web')

        return legacy_response(
            data={
                'access_token': access_token,
                'token_type': 'Bearer',
                'expires_in': ACCESS_TOKEN_EXPIRES_IN,
                'user': {
                    'user_id': user.id,
                    'name': profile_name(user, profile),
                    'role': profile_role(user, profile),
                },
            },
        )


class TaskLoginView(TaskAPIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        if not username or not password:
            return task_response(
                code=400,
                message='用户名和密码不能为空',
                data=None,
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(request, username=username, password=password)
        if user is None:
            if disabled_credentials_user(username, password):
                return task_response(
                    code=403,
                    message='用户已停用',
                    data=None,
                    http_status=status.HTTP_403_FORBIDDEN,
                )
            return task_response(
                code=401,
                message='账号或密码错误',
                data=None,
                http_status=status.HTTP_401_UNAUTHORIZED,
            )

        profile = ensure_user_profile(user)
        if is_disabled_user(user):
            return task_response(
                code=403,
                message='用户已停用',
                data=None,
                http_status=status.HTTP_403_FORBIDDEN,
            )

        audit_service.log_login(user, login_entry='task_api')
        return task_response(
            code=0,
            message='登录成功',
            data={
                'token': make_access_token(user),
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'role': profile_role(user, profile),
                },
            },
        )


class LogoutView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if is_disabled_user(request.user):
            return unauthorized_response()

        audit_service.log_logout(request.user)
        return legacy_response(data=None)


class MeView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def authenticate_request(self, request):
        try:
            authenticated = JWTAuthentication().authenticate(request)
        except exceptions.AuthenticationFailed:
            return None, unauthorized_response()

        if authenticated is None:
            return None, unauthorized_response()

        user, _token = authenticated
        if is_disabled_user(user):
            return None, unauthorized_response()

        return user, None

    def get(self, request):
        user, error_response = self.authenticate_request(request)
        if error_response is not None:
            return error_response

        profile = ensure_user_profile(user)

        return legacy_response(
            data={
                'user_id': user.id,
                'username': user.username,
                'name': profile_name(user, profile),
                'role': profile_role(user, profile),
                'phone': profile.phone if profile else '',
                'status': profile.status if profile else (UserProfile.STATUS_ACTIVE if user.is_active else UserProfile.STATUS_DISABLED),
                'permissions': [],
            },
        )

    def patch(self, request):
        user, error_response = self.authenticate_request(request)
        if error_response is not None:
            return error_response

        serializer = SelfProfileUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return legacy_response(
                code='INVALID_PROFILE',
                message=serializer_error_message(serializer),
                data=None,
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        profile = ensure_user_profile(user)
        if profile is None:
            return legacy_response(
                code='PROFILE_NOT_FOUND',
                message='用户资料不存在',
                data=None,
                http_status=status.HTTP_404_NOT_FOUND,
            )

        profile.name = serializer.validated_data['name']
        profile.phone = serializer.validated_data.get('phone', '')
        profile.save(update_fields=['name', 'phone', 'updated_at'])

        if profile.role == UserProfile.ROLE_WORKER:
            sync_worker_archive(user, profile=profile)

        return legacy_response(
            data={
                'user_id': user.id,
                'username': user.username,
                'name': profile.name,
                'role': profile.role,
                'phone': profile.phone,
                'status': profile.status,
                'permissions': [],
            },
        )


class MePasswordView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def patch(self, request):
        me_view = MeView()
        user, error_response = me_view.authenticate_request(request)
        if error_response is not None:
            return error_response

        serializer = SelfPasswordUpdateSerializer(
            data=request.data,
            context={'user': user},
        )
        if not serializer.is_valid():
            return legacy_response(
                code='INVALID_PASSWORD',
                message=serializer_error_message(serializer),
                data=None,
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password'])
        return legacy_response(data=None)


class AdminUserListCreateView(TaskAPIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]

    def get(self, request):
        users = User.objects.select_related('profile').order_by('id')
        serializer = AdminUserSerializer(users, many=True)
        return task_response(data=serializer.data)

    def post(self, request):
        serializer = AdminUserCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return task_response(
                code=400,
                message=serializer_error_message(serializer),
                data=None,
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.save()
        profile = get_user_profile(user)
        audit_service.log_account_change(
            request.user,
            user,
            change_kind='create',
            detail={
                'role': profile.role if profile else '',
                'status': profile.status if profile else '',
            },
        )
        return task_response(
            code=0,
            message='用户创建成功',
            data=AdminUserSerializer(user).data,
            http_status=status.HTTP_201_CREATED,
        )


class AdminUserDetailUpdateView(TaskAPIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]

    def patch(self, request, id):
        try:
            user = User.objects.select_related('profile').get(id=id)
        except User.DoesNotExist:
            return task_response(
                code=404,
                message='用户不存在',
                data=None,
                http_status=status.HTTP_404_NOT_FOUND,
            )

        old_profile = get_user_profile(user)
        old_role = old_profile.role if old_profile else ''
        password_changed = bool(request.data.get('password', ''))

        serializer = AdminUserUpdateSerializer(
            data=request.data,
            user_instance=user,
        )
        if not serializer.is_valid():
            return task_response(
                code=400,
                message=serializer_error_message(serializer),
                data=None,
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.update(user, serializer.validated_data)
        user = User.objects.select_related('profile').get(id=user.id)
        profile = get_user_profile(user)
        new_role = profile.role if profile else ''
        if password_changed:
            change_kind = 'password_change'
        elif old_role and old_role != new_role:
            change_kind = 'role_change'
        else:
            change_kind = 'update'

        audit_service.log_account_change(
            request.user,
            user,
            change_kind=change_kind,
            detail={
                'previous_role': old_role,
                'target_role': new_role,
                'status': profile.status if profile else '',
                'password_changed': password_changed,
            },
        )
        return task_response(
            code=0,
            message='用户更新成功',
            data=AdminUserDetailSerializer(user).data,
        )


class AdminUserDisableView(TaskAPIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]

    def patch(self, request, id):
        try:
            user = User.objects.select_related('profile').get(id=id)
        except User.DoesNotExist:
            return task_response(
                code=404,
                message='用户不存在',
                data=None,
                http_status=status.HTTP_404_NOT_FOUND,
            )

        profile = get_user_profile(user)
        if profile is None:
            profile = UserProfile.objects.create(
                user=user,
                name=user.get_full_name() or user.username,
                role=UserProfile.ROLE_FARMER,
            )

        user.is_active = False
        user.save(update_fields=['is_active'])
        profile.status = UserProfile.STATUS_DISABLED
        profile.save(update_fields=['status', 'updated_at'])
        audit_service.log_account_change(
            request.user,
            user,
            change_kind='disable',
            detail={'status': profile.status},
        )

        return task_response(
            code=0,
            message='用户已停用',
            data={
                'id': user.id,
                'username': user.username,
                'status': profile.status,
            },
        )


class AdminUserEnableView(TaskAPIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]

    def patch(self, request, id):
        try:
            user = User.objects.select_related('profile').get(id=id)
        except User.DoesNotExist:
            return task_response(
                code=404,
                message='user not found',
                data=None,
                http_status=status.HTTP_404_NOT_FOUND,
            )

        profile = get_user_profile(user)
        if profile is None:
            profile = UserProfile.objects.create(
                user=user,
                name=user.get_full_name() or user.username,
                role=UserProfile.ROLE_FARMER,
            )

        if not user.is_active:
            user.is_active = True
            user.save(update_fields=['is_active'])

        if profile.status != UserProfile.STATUS_ACTIVE:
            profile.status = UserProfile.STATUS_ACTIVE
            profile.save(update_fields=['status', 'updated_at'])

        if profile.role == UserProfile.ROLE_WORKER:
            restore_worker_on_user_enable(user, profile=profile)

        audit_service.log_account_change(
            request.user,
            user,
            change_kind='enable',
            detail={'status': profile.status},
        )

        user = User.objects.select_related('profile').get(id=user.id)
        return task_response(
            code=0,
            message='user enabled',
            data=AdminUserDetailSerializer(user).data,
        )


class AdminUserRoleView(TaskAPIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]

    def patch(self, request, id):
        serializer = AdminUserRoleSerializer(data=request.data)
        if not serializer.is_valid():
            return legacy_response(
                code='INVALID_ROLE',
                message='角色不合法',
                data=None,
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.select_related('profile').get(id=id)
        except User.DoesNotExist:
            return task_response(
                code=404,
                message='用户不存在',
                data=None,
                http_status=status.HTTP_404_NOT_FOUND,
            )

        target_role = serializer.validated_data['role']
        with transaction.atomic():
            profile = get_user_profile(user)
            previous_role = profile.role if profile is not None else None

            if profile is None:
                profile = UserProfile.objects.create(
                    user=user,
                    name=user.get_full_name() or user.username,
                    role=target_role,
                    status=UserProfile.STATUS_ACTIVE if user.is_active else UserProfile.STATUS_DISABLED,
                )
            else:
                profile.role = target_role
                profile.save(update_fields=['role', 'updated_at'])

            if target_role == UserProfile.ROLE_WORKER:
                sync_worker_archive(user, profile=profile)
            elif previous_role == UserProfile.ROLE_WORKER:
                delete_worker_archive(user)

            user = User.objects.select_related('profile').get(id=id)

        audit_service.log_account_change(
            request.user,
            user,
            change_kind='role_change',
            detail={
                'previous_role': previous_role or '',
                'target_role': target_role,
            },
        )

        return legacy_response(
            data=AdminUserDetailSerializer(user).data,
            http_status=status.HTTP_200_OK,
        )
