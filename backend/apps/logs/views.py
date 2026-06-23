from rest_framework import permissions, status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import Log
from .serializers import LogListSerializer, LogQuerySerializer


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


class LogListView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def handle_exception(self, exc):
        if isinstance(exc, ValidationError):
            return api_error(
                'VALIDATION_ERROR',
                serializer_error_message(exc.detail),
                status.HTTP_400_BAD_REQUEST,
            )
        if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
            return api_error('UNAUTHORIZED', '请先登录', status.HTTP_401_UNAUTHORIZED)
        if isinstance(exc, PermissionDenied):
            return api_error('FORBIDDEN', 'permission denied', status.HTTP_403_FORBIDDEN)
        return super().handle_exception(exc)

    def get(self, request):
        try:
            params = LogQuerySerializer.parse_query_params(request.query_params)
        except ValidationError as exc:
            return api_error(
                'VALIDATION_ERROR',
                serializer_error_message(exc.detail),
                status.HTTP_400_BAD_REQUEST,
            )

        queryset = Log.objects.select_related('field', 'worker', 'task').all()

        start_date = params.get('start_date')
        end_date = params.get('end_date')
        if start_date:
            queryset = queryset.filter(
                operation_time__gte=LogQuerySerializer.operation_time_start(start_date),
            )
        if end_date:
            queryset = queryset.filter(
                operation_time__lte=LogQuerySerializer.operation_time_end(end_date),
            )

        field_id = params.get('field_id')
        if field_id:
            queryset = queryset.filter(field_id=field_id)

        worker_id = params.get('worker_id')
        if worker_id:
            queryset = queryset.filter(worker_id=worker_id)

        pest_type = params.get('pest_type')
        if pest_type:
            queryset = queryset.filter(pest_type__icontains=pest_type)

        page = params.get('page', 1)
        page_size = params.get('page_size', 20)
        total = queryset.count()
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        items = queryset[start_index:end_index]

        serializer = LogListSerializer(items, many=True)
        return api_response(
            data={
                'items': serializer.data,
                'page': page,
                'page_size': page_size,
                'total': total,
            },
        )
