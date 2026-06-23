from rest_framework import permissions, status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.users.permissions import IsActiveManager

from .models import AuditRecord
from .serializers import AuditRecordListSerializer, AuditRecordQuerySerializer
from .services import (
    EXPORT_FORMATS,
    export_audit_records_excel,
    export_audit_records_pdf,
    log_audit_export,
)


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
            if isinstance(messages, dict):
                nested = serializer_error_message(messages)
                if nested:
                    return f'{field}: {nested}'
            if isinstance(messages, (list, tuple)) and messages:
                return f'{field}: {messages[0]}'
            return f'{field}: {messages}'
    if isinstance(errors, (list, tuple)) and errors:
        return str(errors[0])
    return 'invalid request'


def build_audit_record_queryset(params):
    queryset = AuditRecord.objects.select_related('actor_user', 'actor_user__profile').all()

    start_date = params.get('start_date')
    if start_date:
        queryset = queryset.filter(created_at__gte=AuditRecordQuerySerializer.start_of_day(start_date))

    end_date = params.get('end_date')
    if end_date:
        queryset = queryset.filter(created_at__lte=AuditRecordQuerySerializer.end_of_day(end_date))

    record_type = params.get('record_type')
    if record_type:
        queryset = queryset.filter(record_type=record_type)

    action_type = params.get('action_type')
    if action_type:
        queryset = queryset.filter(action_type=action_type)

    return queryset


class AuditRecordBaseView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsActiveManager]

    def handle_exception(self, exc):
        if isinstance(exc, ValidationError):
            return api_error(
                'VALIDATION_ERROR',
                serializer_error_message(exc.detail),
                status.HTTP_400_BAD_REQUEST,
            )
        if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
            return api_error('UNAUTHORIZED', 'please login first', status.HTTP_401_UNAUTHORIZED)
        if isinstance(exc, PermissionDenied):
            return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)
        return super().handle_exception(exc)

    def http_method_not_allowed(self, request, *args, **kwargs):
        return api_error('METHOD_NOT_ALLOWED', 'method not allowed', status.HTTP_405_METHOD_NOT_ALLOWED)


class AuditRecordListView(AuditRecordBaseView):
    def get(self, request):
        params = AuditRecordQuerySerializer.parse_query_params(request.query_params)
        queryset = build_audit_record_queryset(params)

        page = params.get('page', 1)
        page_size = params.get('page_size', 20)
        total = queryset.count()
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        items = queryset[start_index:end_index]

        serializer = AuditRecordListSerializer(items, many=True)
        return api_response(
            data={
                'items': serializer.data,
                'page': page,
                'page_size': page_size,
                'total': total,
            },
        )


class AuditRecordExportView(AuditRecordBaseView):
    def perform_content_negotiation(self, request, force=False):
        renderer = self.renderer_classes[0]()
        return (renderer, renderer.media_type)

    def get(self, request):
        params = AuditRecordQuerySerializer.parse_query_params(request.query_params)
        export_format = request.query_params.get('format', 'xlsx').lower()
        if export_format not in EXPORT_FORMATS:
            return api_error(
                'VALIDATION_ERROR',
                'format: must be "xlsx" or "pdf"',
                status.HTTP_400_BAD_REQUEST,
            )

        queryset = build_audit_record_queryset(params)
        export_count = queryset.count()
        log_audit_export(
            request.user,
            export_format=export_format,
            filters=params,
            item_count=export_count,
        )

        if export_format == 'xlsx':
            return export_audit_records_excel(queryset)
        return export_audit_records_pdf(queryset)
