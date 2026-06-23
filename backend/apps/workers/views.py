from django.db import transaction
from django.http import Http404
from rest_framework import permissions, serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.tasks.models import Task
from apps.users.permissions import IsActiveManager
from apps.users.models import UserProfile
from apps.users.profile_utils import disable_worker_user

from .models import Worker
from .serializers import WorkerAccountCreateSerializer, WorkerSerializer


def api_response(data=None, code="OK", message="success"):
    return Response({"code": code, "message": message, "data": data})


def api_error(message, code="ERROR", status_code=400):
    return Response(
        {"code": code, "message": message, "data": None},
        status=status_code,
    )


class WorkerPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    page_query_param = "page"

    def get_paginated_response(self, data):
        return Response(
            {
                "code": "OK",
                "message": "success",
                "data": {
                    "items": data,
                    "page": self.page.number,
                    "page_size": self.get_page_size(self.request),
                    "total": self.page.paginator.count,
                },
            }
        )


class WorkerViewSet(ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]
    queryset = Worker.objects.select_related("user", "user__profile").all()
    serializer_class = WorkerSerializer
    pagination_class = WorkerPagination
    http_method_names = ["get", "post", "put", "delete", "head", "options"]

    def get_queryset(self):
        return Worker.objects.select_related("user", "user__profile").filter(
            user__isnull=False,
            user__is_active=True,
            user__profile__role=UserProfile.ROLE_WORKER,
            user__profile__status=UserProfile.STATUS_ACTIVE,
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return api_response(
            data={
                "items": serializer.data,
                "page": 1,
                "page_size": len(serializer.data),
                "total": len(serializer.data),
            }
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return api_error(
                self._format_errors(serializer.errors),
                code="VALIDATION_ERROR",
                status_code=400,
            )
        self.perform_create(serializer)
        return Response(
            {"code": "OK", "message": "success", "data": serializer.data},
            status=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
        except Http404:
            return api_error("工人不存在", code="NOT_FOUND", status_code=404)
        serializer = self.get_serializer(instance)
        return api_response(data=serializer.data)

    def update(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
        except Http404:
            return api_error("工人不存在", code="NOT_FOUND", status_code=404)

        serializer = self.get_serializer(instance, data=request.data, partial=False)
        if not serializer.is_valid():
            return api_error(
                self._format_errors(serializer.errors),
                code="VALIDATION_ERROR",
                status_code=400,
            )
        self.perform_update(serializer)
        return api_response(data=serializer.data)

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
        except Http404:
            return api_error("工人不存在", code="NOT_FOUND", status_code=404)

        if instance.status != 'idle':
            return api_error(
                '仅空闲状态的工人可删除，请先将工人状态设为空闲',
                code='WORKER_NOT_IDLE',
                status_code=400,
            )

        user = instance.user
        if user is not None:
            active_count = Task.objects.filter(
                worker_id=user.id,
                status__in=Task.OPEN_STATUSES,
            ).count()
            if active_count > 0:
                return api_error(
                    f'该工人仍有 {active_count} 个进行中的任务，请先取消或重分配后再删除',
                    code='WORKER_HAS_ACTIVE_TASKS',
                    status_code=400,
                )

        with transaction.atomic():
            self.perform_destroy(instance)
            if user is not None:
                disable_worker_user(user)

        return api_response(data=None, message='已删除')

    @staticmethod
    def _format_errors(errors):
        messages = []
        for field, msgs in errors.items():
            for msg in msgs:
                messages.append(f"{field}: {msg}")
        return "; ".join(messages)


class WorkerAccountCreateView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]

    def post(self, request, id):
        try:
            worker = Worker.objects.select_related("user", "user__profile").get(id=id)
        except Worker.DoesNotExist:
            return Response(
                {"code": 404, "message": "工人不存在", "data": None},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = WorkerAccountCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "code": 400,
                    "message": WorkerViewSet._format_errors(serializer.errors),
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            worker = serializer.create_for_worker(worker, serializer.validated_data)
        except serializers.ValidationError as exc:
            return Response(
                {
                    "code": 400,
                    "message": WorkerViewSet._format_errors(exc.detail),
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {"code": "OK", "message": "success", "data": WorkerSerializer(worker).data},
            status=status.HTTP_201_CREATED,
        )
