from django.db import IntegrityError
from django.utils import timezone
from rest_framework import permissions, serializers, status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.audit import services as audit_service
from apps.fields.models import Field
from apps.users.models import UserProfile
from apps.users.permissions import is_disabled_user
from apps.users.profile_utils import ensure_user_profile

from .models import Task
from .serializers import (
    DuplicateTaskError,
    RecommendWorkersQuerySerializer,
    TaskCompleteSerializer,
    TaskCreateSerializer,
    TaskListQuerySerializer,
    TaskSerializer,
    TaskStatusUpdateSerializer,
    WorkerTaskStatusPatchSerializer,
    get_assignable_worker,
)
from .services.recommendation import recommend_workers
from .services import TaskCompleteError, complete_task
from .services.idempotency import IdempotencyKeyService
from .services.worker_status import sync_worker_status_by_user_id


def api_response(data=None, code='OK', message='success', http_status=status.HTTP_200_OK):
    return Response(
        {
            'code': code,
            'message': message,
            'data': data,
        },
        status=http_status,
    )


def api_error(code, message, http_status):
    return api_response(
        data=None,
        code=code,
        message=message,
        http_status=http_status,
    )


def serializer_error_message(errors):
    if isinstance(errors, dict):
        for field, messages in errors.items():
            if isinstance(messages, (list, tuple)) and messages:
                return f'{field}: {messages[0]}'
            return f'{field}: {messages}'
    if isinstance(errors, (list, tuple)) and errors:
        return str(errors[0])
    return 'invalid request'


def has_duplicate_task_error(errors):
    for error in errors.get('non_field_errors', []):
        if getattr(error, 'code', None) == 'duplicate_task':
            return True
    return False


def user_role(user):
    if user.is_staff or user.is_superuser:
        return UserProfile.ROLE_MANAGER

    profile = ensure_user_profile(user)
    return profile.role if profile else ''


def complete_serializer_error_response(errors):
    photos_errors = errors.get('photos')
    if photos_errors:
        error = photos_errors[0] if isinstance(photos_errors, list) else photos_errors
        code = getattr(error, 'code', None)
        message = str(error)
        if code == 'photo_required':
            return api_error('PHOTO_REQUIRED', message, status.HTTP_400_BAD_REQUEST)
        if code == 'invalid_photos':
            return api_error('INVALID_PHOTOS', message, status.HTTP_400_BAD_REQUEST)
        if code == 'unsupported_media_type':
            return api_error('UNSUPPORTED_MEDIA_TYPE', message, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)
        if code == 'file_too_large':
            return api_error('FILE_TOO_LARGE', message, status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
    return api_error(
        'VALIDATION_ERROR',
        serializer_error_message(errors),
        status.HTTP_400_BAD_REQUEST,
    )


class TaskBaseAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if response is None:
            return response

        if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
            response.data = {
                'code': 'UNAUTHORIZED',
                'message': str(response.data.get('detail', 'unauthorized')),
                'data': None,
            }
        elif isinstance(exc, PermissionDenied):
            response.data = {
                'code': 'FORBIDDEN',
                'message': 'permission denied',
                'data': None,
            }
        return response

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if is_disabled_user(request.user):
            raise NotAuthenticated('user disabled')


class TaskListCreateView(TaskBaseAPIView):
    def get(self, request):
        role = user_role(request.user)

        if role == UserProfile.ROLE_FARMER:
            return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)

        # ── 解析查询参数 ──────────────────────────────────────────────
        query_serializer = TaskListQuerySerializer(data=request.query_params)
        if not query_serializer.is_valid():
            return api_error(
                'VALIDATION_ERROR',
                serializer_error_message(query_serializer.errors),
                status.HTTP_400_BAD_REQUEST,
            )

        params = query_serializer.validated_data

        # ── 基础查询 + 角色过滤 ───────────────────────────────────────
        queryset = Task.objects.select_related('field', 'worker', 'worker__profile')

        is_manager = role == UserProfile.ROLE_MANAGER
        if is_manager:
            worker_id = params.get('worker_id')
            if worker_id:
                queryset = queryset.filter(worker_id=worker_id)
        elif role == UserProfile.ROLE_WORKER:
            # 工人只能看自己的任务，忽略 worker_id 参数
            queryset = queryset.filter(worker=request.user)
        else:
            return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)

        # ── 组合筛选（AND）─────────────────────────────────────────────
        status_list = params.get('status')
        if status_list:
            queryset = queryset.filter(status__in=status_list)

        field_id = params.get('field_id')
        if field_id:
            queryset = queryset.filter(field_id=field_id)

        pest_type = params.get('pest_type')
        if pest_type:
            queryset = queryset.filter(pest_type__icontains=pest_type)

        priority = params.get('priority')
        if priority:
            queryset = queryset.filter(priority=priority)

        start_date = params.get('start_date')
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)

        end_date = params.get('end_date')
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)

        # ── 排序 ──────────────────────────────────────────────────────
        queryset = queryset.order_by('-priority', '-created_at')

        # ── 分页 ──────────────────────────────────────────────────────
        page = params.get('page', 1)
        page_size = min(int(params.get('page_size', 20)), 100)
        total = queryset.count()
        offset = (page - 1) * page_size
        items = queryset[offset:offset + page_size]

        serializer = TaskSerializer(items, many=True)
        return api_response(data={
            'items': serializer.data,
            'page': page,
            'page_size': page_size,
            'total': total,
        })

    def post(self, request):
        if user_role(request.user) != UserProfile.ROLE_MANAGER:
            return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)

        # === 幂等键检查 ===
        idempotency_key = (request.headers.get('Idempotency-Key', '') or '').strip() or None

        if idempotency_key:
            cached = IdempotencyKeyService.check(idempotency_key)
            if cached is not None:
                if cached.get('__duplicate__'):
                    # 极端并发场景：锁竞争方未能在窗口期内读到结果
                    # 直接查询数据库，尝试返回已被并发请求创建的任务
                    existing = self._find_existing_task(request)
                    if existing is not None:
                        return api_response(
                            data=TaskSerializer(existing).data,
                            http_status=status.HTTP_200_OK,
                        )
                    # 数据库中也找不到 → 锁已过期，继续创建
                else:
                    # 命中幂等缓存，返回已有结果
                    return Response(
                        cached['body'],
                        status=cached['status_code'],
                    )

        # === 原有校验逻辑 ===
        serializer = TaskCreateSerializer(
            data=request.data,
            context={'request': request},
        )
        try:
            is_valid = serializer.is_valid()
        except DuplicateTaskError as exc:
            return api_error(
                'DUPLICATE_TASK',
                serializer_error_message(exc.detail),
                status.HTTP_400_BAD_REQUEST,
            )

        if not is_valid:
            if has_duplicate_task_error(serializer.errors):
                return api_error(
                    'DUPLICATE_TASK',
                    serializer_error_message(serializer.errors),
                    status.HTTP_400_BAD_REQUEST,
                )
            return api_error(
                'VALIDATION_ERROR',
                serializer_error_message(serializer.errors),
                status.HTTP_400_BAD_REQUEST,
            )

        task = serializer.save()
        sync_worker_status_by_user_id(task.worker_id)
        response_data = TaskSerializer(task).data
        http_status = status.HTTP_201_CREATED

        # 存储幂等结果
        if idempotency_key:
            IdempotencyKeyService.store(idempotency_key, {
                'task_id': task.id,
                'status_code': http_status,
                'body': {
                    'code': 'OK',
                    'message': 'success',
                    'data': response_data,
                },
            })

        return api_response(
            data=response_data,
            http_status=http_status,
        )

    def _find_existing_task(self, request):
        """幂等回退：根据请求参数在数据库中查找匹配的开放任务。"""
        field_id = request.data.get('field_id')
        pest_type = request.data.get('pest_type')
        if not field_id or not pest_type:
            return None
        return Task.objects.filter(
            field_id=field_id,
            pest_type=pest_type,
            status__in=Task.OPEN_STATUSES,
            created_by=request.user,
        ).first()


class RecommendWorkersView(TaskBaseAPIView):
    def get(self, request):
        if user_role(request.user) != UserProfile.ROLE_MANAGER:
            return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)

        query_serializer = RecommendWorkersQuerySerializer(data=request.query_params)
        if not query_serializer.is_valid():
            return api_error(
                'VALIDATION_ERROR',
                serializer_error_message(query_serializer.errors),
                status.HTTP_400_BAD_REQUEST,
            )

        params = query_serializer.validated_data
        field_id = params['field_id']

        if not Field.objects.filter(id=field_id, status=Field.STATUS_ACTIVE).exists():
            return api_error('FIELD_NOT_FOUND', 'field not found or disabled', status.HTTP_404_NOT_FOUND)

        data = recommend_workers(
            field_id=field_id,
            pest_type=params.get('pest_type'),
            task_id=params.get('task_id'),
            limit=params.get('limit', 20),
        )
        field = Field.objects.get(id=field_id)
        audit_service.log_worker_recommendation(
            request.user,
            field=field,
            pest_type=params.get('pest_type'),
            recommended=data.get('recommended'),
            workers=data.get('workers', []),
            total=data.get('total', 0),
            task_id=params.get('task_id'),
        )
        return api_response(data=data)


class TaskDetailView(TaskBaseAPIView):
    def get(self, request, id):
        try:
            task = Task.objects.select_related('field', 'worker', 'worker__profile').get(id=id)
        except Task.DoesNotExist:
            return api_error('NOT_FOUND', 'task not found', status.HTTP_404_NOT_FOUND)

        role = user_role(request.user)
        can_view = role == UserProfile.ROLE_MANAGER or (
            role == UserProfile.ROLE_WORKER and task.worker_id == request.user.id
        )
        if not can_view:
            return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)

        return api_response(data=TaskSerializer(task).data)


class TaskStatusUpdateView(TaskBaseAPIView):
    ACTION_STATUS_MAP = {
        TaskStatusUpdateSerializer.ACTION_CONFIRM: {
            Task.STATUS_ASSIGNED: Task.STATUS_CONFIRMED,
        },
        TaskStatusUpdateSerializer.ACTION_START: {
            Task.STATUS_CONFIRMED: Task.STATUS_IN_PROGRESS,
        },
        TaskStatusUpdateSerializer.ACTION_REJECT: {
            Task.STATUS_ASSIGNED: Task.STATUS_REJECTED,
            Task.STATUS_CONFIRMED: Task.STATUS_REJECTED,
        },
    }
    MANAGER_CANCEL_STATUSES = set(Task.OPEN_STATUSES)
    MANAGER_REASSIGN_STATUSES = {
        Task.STATUS_PENDING,
        Task.STATUS_REJECTED,
        Task.STATUS_CANCELLED,
    }

    def patch(self, request, task_id):
        serializer = WorkerTaskStatusPatchSerializer(data=request.data)
        if not serializer.is_valid():
            return api_error(
                'VALIDATION_ERROR',
                serializer_error_message(serializer.errors),
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            task = Task.objects.select_related('field', 'worker', 'worker__profile').get(id=task_id)
        except Task.DoesNotExist:
            return api_error('NOT_FOUND', 'task not found', status.HTTP_404_NOT_FOUND)

        role = user_role(request.user)
        if role != UserProfile.ROLE_WORKER or task.worker_id != request.user.id:
            return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)

        next_status = serializer.validated_data['status']
        if task.status != Task.STATUS_ASSIGNED:
            return api_error(
                'VALIDATION_ERROR',
                f'status: cannot change task in status "{task.status}"',
                status.HTTP_400_BAD_REQUEST,
            )

        task.status = next_status
        update_fields = ['status', 'updated_at']
        note = serializer.validated_data.get('note', '')
        if note:
            task.note = note
            update_fields.append('note')
        task.save(update_fields=update_fields)
        audit_service.log_task_status_change(
            request.user,
            task,
            from_status=Task.STATUS_ASSIGNED,
            to_status=next_status,
            note=note,
        )

        return api_response(data=TaskSerializer(task).data)

    def put(self, request, task_id):
        # === 幂等键检查 ===
        idempotency_key = (request.headers.get('Idempotency-Key', '') or '').strip() or None

        if idempotency_key:
            cached = IdempotencyKeyService.check(idempotency_key)
            if cached is not None:
                if cached.get('__duplicate__'):
                    # 并发竞争：等待后查询数据库
                    from time import sleep
                    for _ in range(5):
                        sleep(0.15)
                        cached = IdempotencyKeyService.check(idempotency_key)
                        if cached is not None and not cached.get('__duplicate__'):
                            break
                    if cached is None or cached.get('__duplicate__'):
                        # 最终回退：直接执行业务逻辑（锁已过期则正常执行）
                        pass
                    else:
                        return Response(cached['body'], status=cached['status_code'])
                else:
                    return Response(cached['body'], status=cached['status_code'])

        action = request.data.get('action')
        if action == TaskStatusUpdateSerializer.ACTION_COMPLETE:
            response = self._complete_task(request, task_id)
        else:
            response = self._update_task_status(request, task_id)

        # 存储幂等结果
        if idempotency_key and 200 <= response.status_code < 300:
            IdempotencyKeyService.store(idempotency_key, {
                'task_id': task_id,
                'status_code': response.status_code,
                'body': response.data,
            })

        return response

    def _complete_task(self, request, task_id):
        serializer = TaskCompleteSerializer(
            data=request.data,
            context={'request': request},
        )
        if not serializer.is_valid():
            return complete_serializer_error_response(serializer.errors)

        try:
            data = complete_task(
                request=request,
                task_id=task_id,
                drug_used=serializer.validated_data['drug_used'],
                dosage_actual=serializer.validated_data['dosage_actual'],
                note=serializer.validated_data.get('note', ''),
                photos=serializer.validated_data['photos'],
                version=serializer.validated_data['version'],
                user_role=user_role(request.user),
            )
        except TaskCompleteError as exc:
            return api_error(exc.code, exc.message, exc.http_status)
        task = Task.objects.select_related('field').get(id=task_id)
        audit_service.log_task_status_change(
            request.user,
            task,
            from_status=Task.STATUS_IN_PROGRESS,
            to_status=Task.STATUS_COMPLETED,
            note=serializer.validated_data.get('note', ''),
        )

        return api_response(data=data)

    def _update_task_status(self, request, task_id):
        serializer = TaskStatusUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return api_error(
                'VALIDATION_ERROR',
                serializer_error_message(serializer.errors),
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            task = Task.objects.select_related('worker', 'worker__profile').get(id=task_id)
        except Task.DoesNotExist:
            return api_error('TASK_NOT_FOUND', 'task not found', status.HTTP_404_NOT_FOUND)

        role = user_role(request.user)
        if role == UserProfile.ROLE_MANAGER:
            return self._update_manager_task_status(task, serializer.validated_data, request.user)
        if role == UserProfile.ROLE_WORKER and task.worker_id == request.user.id:
            return self._update_worker_task_status(task, serializer.validated_data, request.user)
        return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)

    def _update_worker_task_status(self, task, validated_data, actor_user):
        action = validated_data['action']
        note = validated_data.get('note', '')
        from_status = task.status

        if action not in self.ACTION_STATUS_MAP:
            return api_error(
                'VALIDATION_ERROR',
                f'action: unsupported action "{action}"',
                status.HTTP_400_BAD_REQUEST,
            )

        next_status = self.ACTION_STATUS_MAP[action].get(task.status)
        if next_status is None:
            return api_error(
                'VALIDATION_ERROR',
                f'action: cannot {action} task in status "{task.status}"',
                status.HTTP_400_BAD_REQUEST,
            )

        version = validated_data['version']
        updated_at = timezone.now()
        update_fields = {
            'status': next_status,
            'version': version + 1,
            'updated_at': updated_at,
        }
        if action == TaskStatusUpdateSerializer.ACTION_REJECT:
            update_fields['note'] = note

        updated_count = Task.objects.filter(
            pk=task.id,
            version=version,
            status=task.status,
        ).update(**update_fields)
        if updated_count == 0:
            return api_error(
                'VERSION_CONFLICT',
                'task version conflict',
                status.HTTP_409_CONFLICT,
            )
        sync_worker_status_by_user_id(task.worker_id)
        audit_service.log_task_status_change(
            actor_user,
            task,
            from_status=from_status,
            to_status=next_status,
            note=note,
        )

        return api_response(
            data={
                'task_id': task.id,
                'status': next_status,
                'version': version + 1,
                'updated_at': updated_at,
            },
        )

    def _update_manager_task_status(self, task, validated_data, actor_user):
        action = validated_data['action']
        version = validated_data['version']
        note = validated_data.get('note', '')

        if action == TaskStatusUpdateSerializer.ACTION_CANCEL:
            return self._manager_cancel_task(task, version, note, actor_user)
        if action == TaskStatusUpdateSerializer.ACTION_REASSIGN:
            return self._manager_reassign_task(task, version, validated_data.get('worker_id'), note, actor_user)

        return api_error(
            'VALIDATION_ERROR',
            f'action: unsupported manager action "{action}"',
            status.HTTP_400_BAD_REQUEST,
        )

    def _manager_cancel_task(self, task, version, note, actor_user):
        from_status = task.status
        if task.status not in self.MANAGER_CANCEL_STATUSES:
            return api_error(
                'TASK_STATE_CONFLICT',
                f'action: cannot cancel task in status "{task.status}"',
                status.HTTP_400_BAD_REQUEST,
            )

        updated_at = timezone.now()
        updated_count = Task.objects.filter(
            pk=task.id,
            version=version,
            status=task.status,
        ).update(
            status=Task.STATUS_CANCELLED,
            note=note,
            version=version + 1,
            updated_at=updated_at,
        )
        if updated_count == 0:
            return api_error(
                'VERSION_CONFLICT',
                'task version conflict',
                status.HTTP_409_CONFLICT,
            )
        sync_worker_status_by_user_id(task.worker_id)
        audit_service.log_task_status_change(
            actor_user,
            task,
            from_status=from_status,
            to_status=Task.STATUS_CANCELLED,
            note=note,
        )

        return api_response(
            data={
                'task_id': task.id,
                'status': Task.STATUS_CANCELLED,
                'version': version + 1,
                'updated_at': updated_at,
            },
        )

    def _manager_reassign_task(self, task, version, worker_id, note, actor_user):
        from_status = task.status
        if not worker_id:
            return api_error(
                'VALIDATION_ERROR',
                'worker_id: this field is required',
                status.HTTP_400_BAD_REQUEST,
            )

        if task.status not in self.MANAGER_REASSIGN_STATUSES and task.worker_id is not None:
            return api_error(
                'VALIDATION_ERROR',
                f'action: cannot reassign task in status "{task.status}"',
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            worker = get_assignable_worker(worker_id)
        except serializers.ValidationError:
            return api_error(
                'VALIDATION_ERROR',
                'worker_id: worker_id must belong to an active worker',
                status.HTTP_400_BAD_REQUEST,
            )

        # 原工人不可再次被分配该任务（拒绝后 task.worker_id 仍为原工人）
        if task.status == Task.STATUS_REJECTED and worker_id == task.worker_id:
            return api_error(
                'VALIDATION_ERROR',
                'worker_id: cannot reassign to the worker who rejected this task',
                status.HTTP_400_BAD_REQUEST,
            )

        # 同地块+虫害类型已有另一条开放任务时，提前返回 409
        if Task.objects.filter(
            field_id=task.field_id,
            pest_type=task.pest_type,
            status__in=Task.OPEN_STATUSES,
        ).exclude(pk=task.pk).exists():
            return api_error(
                'DUPLICATE_TASK',
                '该地块已存在同类型的进行中任务，请先完成或取消后再重新分配',
                status.HTTP_409_CONFLICT,
            )

        updated_at = timezone.now()
        update_fields = {
            'worker': worker,
            'status': Task.STATUS_ASSIGNED,
            'version': version + 1,
            'updated_at': updated_at,
        }
        if note:
            update_fields['note'] = note

        try:
            updated_count = Task.objects.filter(
                pk=task.id,
                version=version,
                status=task.status,
            ).update(**update_fields)
        except IntegrityError:
            return api_error(
                'DUPLICATE_TASK',
                '该地块已存在同类型的进行中任务，请先完成或取消后再重新分配',
                status.HTTP_409_CONFLICT,
            )
        if updated_count == 0:
            return api_error(
                'VERSION_CONFLICT',
                'task version conflict',
                status.HTTP_409_CONFLICT,
            )
        previous_worker_id = task.worker_id
        audit_service.log_task_status_change(
            actor_user,
            task,
            from_status=from_status,
            to_status=Task.STATUS_ASSIGNED,
            note=note,
        )
        sync_worker_status_by_user_id(previous_worker_id)
        sync_worker_status_by_user_id(worker.id)

        profile = ensure_user_profile(worker)

        return api_response(
            data={
                'task_id': task.id,
                'status': Task.STATUS_ASSIGNED,
                'version': version + 1,
                'updated_at': updated_at,
                'worker': {
                    'user_id': worker.id,
                    'name': profile.name if profile else (worker.get_full_name() or worker.username),
                },
            },
        )
