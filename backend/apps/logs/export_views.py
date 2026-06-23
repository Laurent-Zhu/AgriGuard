from rest_framework import permissions, status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.audit import services as audit_service

from .serializers import LogQuerySerializer
from .services.export_service import build_log_queryset, export_logs_excel, export_logs_pdf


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


class LogExportView(APIView):
    """日志导出接口

    GET /api/v1/logs/export?format=xlsx|pdf&start_date=...&end_date=...
    支持与日志列表完全一致的筛选条件。
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    FORMAT_EXCEL = 'xlsx'
    FORMAT_PDF = 'pdf'

    def handle_exception(self, exc):
        if isinstance(exc, ValidationError):
            return api_error(
                'VALIDATION_ERROR',
                serializer_error_message(exc.detail),
                status.HTTP_400_BAD_REQUEST,
            )
        if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
            return api_error('FORBIDDEN', '请先登录', status.HTTP_403_FORBIDDEN)
        if isinstance(exc, PermissionDenied):
            return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)
        return super().handle_exception(exc)

    def perform_content_negotiation(self, request, force=False):
        """绕过 DRF 对 ?format= 的内容协商，避免导出格式参数与 DRF 冲突。"""
        renderer = self.renderer_classes[0]()
        return (renderer, renderer.media_type)

    def get(self, request):
        validated_params = LogQuerySerializer.parse_query_params(request.query_params)

        export_format = request.query_params.get('format', self.FORMAT_EXCEL).lower()
        if export_format not in (self.FORMAT_EXCEL, self.FORMAT_PDF):
            return api_error(
                'VALIDATION_ERROR',
                f'format: must be "{self.FORMAT_EXCEL}" or "{self.FORMAT_PDF}"',
                status.HTTP_400_BAD_REQUEST,
            )

        queryset = build_log_queryset(validated_params)
        audit_service.log_operation_log_export(
            request.user,
            export_format=export_format,
            filters=validated_params,
            item_count=queryset.count(),
        )

        if export_format == self.FORMAT_EXCEL:
            return export_logs_excel(queryset)
        return export_logs_pdf(queryset)
