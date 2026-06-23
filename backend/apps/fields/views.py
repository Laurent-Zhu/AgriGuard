from django.http import Http404
from rest_framework import permissions
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.tasks.models import Task
from apps.users.permissions import IsActiveManager, is_manager_user

from .models import Field
from .serializers import FieldSerializer
from .utils import annotate_open_task_count


def api_response(data=None, code="OK", message="success"):
    """统一成功响应格式"""
    return Response({"code": code, "message": message, "data": data})


def api_error(message, code="ERROR", status=400):
    """统一错误响应格式"""
    return Response({"code": code, "message": message, "data": None}, status=status)


class FieldPagination(PageNumberPagination):
    """地块列表分页，与 DRF 全局配置一致，默认 page_size=20"""
    page_size = 20
    page_size_query_param = 'page_size'
    page_query_param = 'page'

    def get_paginated_response(self, data):
        return Response({
            "code": "OK",
            "message": "success",
            "data": {
                "items": data,
                "page": self.page.number,
                "page_size": self.get_page_size(self.request),
                "total": self.page.paginator.count,
            }
        })


class FieldViewSet(ModelViewSet):
    """地块 CRUD 接口
    - GET    /api/v1/fields/      → 分页列表（默认仅正常地块，status=all 含停用）
    - POST   /api/v1/fields/      → 创建地块
    - GET    /api/v1/fields/{id}/ → 地块详情
    - PUT    /api/v1/fields/{id}/ → 全量编辑地块
    """
    authentication_classes = [JWTAuthentication]
    queryset = Field.objects.all()
    serializer_class = FieldSerializer
    pagination_class = FieldPagination
    http_method_names = ['get', 'post', 'put', 'head', 'options']

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated()]
        return [permissions.IsAuthenticated(), IsActiveManager()]

    def get_queryset(self):
        queryset = annotate_open_task_count(Field.objects.all())
        status_param = self.request.query_params.get('status', 'active')
        if status_param == 'all':
            if not is_manager_user(self.request.user):
                status_param = 'active'
        if status_param == 'active':
            queryset = queryset.filter(status=Field.STATUS_ACTIVE)
        elif status_param == 'disabled':
            if not is_manager_user(self.request.user):
                queryset = queryset.filter(status=Field.STATUS_ACTIVE)
            else:
                queryset = queryset.filter(status=Field.STATUS_DISABLED)
        return queryset

    def get_object(self):
        pk = self.kwargs.get('pk')
        if pk is not None and is_manager_user(self.request.user) and self.action in ('retrieve', 'update'):
            try:
                return annotate_open_task_count(Field.objects).get(pk=pk)
            except Field.DoesNotExist as exc:
                raise Http404 from exc
        return super().get_object()

    def list(self, request, *args, **kwargs):
        """分页查询地块列表"""
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return api_response(data={
            "items": serializer.data,
            "page": 1,
            "page_size": len(serializer.data),
            "total": len(serializer.data),
        })

    def create(self, request, *args, **kwargs):
        """创建地块，field_name 为必填字段"""
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return api_error(
                self._format_errors(serializer.errors),
                code="VALIDATION_ERROR",
                status=400,
            )
        self.perform_create(serializer)
        return Response(
            {"code": "OK", "message": "success", "data": serializer.data},
            status=201,
        )

    def retrieve(self, request, *args, **kwargs):
        """获取单个地块详情"""
        try:
            instance = self.get_object()
        except Http404:
            return api_error("地块不存在", code="NOT_FOUND", status=404)
        serializer = self.get_serializer(instance)
        return api_response(data=serializer.data)

    def update(self, request, *args, **kwargs):
        """全量编辑地块，field_id 不可修改"""
        try:
            instance = self.get_object()
        except Http404:
            return api_error("地块不存在", code="NOT_FOUND", status=404)

        serializer = self.get_serializer(instance, data=request.data, partial=False)
        if not serializer.is_valid():
            return api_error(
                self._format_errors(serializer.errors),
                code="VALIDATION_ERROR",
                status=400,
            )
        self.perform_update(serializer)
        return api_response(data=serializer.data)

    @staticmethod
    def _format_errors(errors):
        """将 DRF 的字段级错误格式化为单行字符串"""
        messages = []
        for field, msgs in errors.items():
            for msg in msgs:
                messages.append(f"{field}: {msg}")
        return "; ".join(messages)


class FieldDisableView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]

    def patch(self, request, id):
        try:
            field = annotate_open_task_count(Field.objects).get(id=id)
        except Field.DoesNotExist:
            return api_error('地块不存在', code='NOT_FOUND', status=404)

        if field.status == Field.STATUS_DISABLED:
            return api_error('地块已处于停用状态', code='FIELD_ALREADY_DISABLED', status=400)

        active_count = Task.objects.filter(
            field_id=field.id,
            status__in=Task.OPEN_STATUSES,
        ).count()
        if active_count > 0:
            return api_error(
                f'该地块仍有 {active_count} 个进行中的任务，无法停用，请先取消或处理相关任务',
                code='FIELD_HAS_ACTIVE_TASKS',
                status=400,
            )

        field.status = Field.STATUS_DISABLED
        field.save(update_fields=['status', 'updated_at'])
        serializer = FieldSerializer(field)
        return api_response(data=serializer.data, message='地块已停用')


class FieldEnableView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]

    def patch(self, request, id):
        try:
            field = annotate_open_task_count(Field.objects).get(id=id)
        except Field.DoesNotExist:
            return api_error('地块不存在', code='NOT_FOUND', status=404)

        if field.status == Field.STATUS_ACTIVE:
            return api_error('地块已处于正常状态', code='FIELD_ALREADY_ACTIVE', status=400)

        field.status = Field.STATUS_ACTIVE
        field.save(update_fields=['status', 'updated_at'])
        serializer = FieldSerializer(field)
        return api_response(data=serializer.data, message='地块已启用')
