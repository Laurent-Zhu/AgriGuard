from rest_framework import permissions, status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.fields.models import Field
from apps.users.permissions import is_disabled_user, is_manager_user

from .serializers import HighRiskActionRequestSerializer, RiskPredictionQuerySerializer
from .services import build_field_risk_prediction
from .services import build_high_risk_action


def api_response(code, message, data=None, http_status=status.HTTP_200_OK):
    return Response(
        {"code": code, "message": message, "data": data},
        status=http_status,
    )


class PredictionBaseAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if response is None:
            return response

        if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
            response.data = {
                "code": "UNAUTHORIZED",
                "message": str(response.data.get("detail", "unauthorized")),
                "data": None,
            }
        elif isinstance(exc, PermissionDenied):
            response.data = {
                "code": "FORBIDDEN",
                "message": "permission denied",
                "data": None,
            }
        return response

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if is_disabled_user(request.user):
            raise NotAuthenticated("user disabled")


class HighRiskActionView(PredictionBaseAPIView):
    """Return action suggestions for high-risk prediction results."""

    def post(self, request):
        serializer = HighRiskActionRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return api_response(
                "VALIDATION_ERROR",
                _first_error_message(serializer.errors),
                None,
                status.HTTP_400_BAD_REQUEST,
            )

        data = build_high_risk_action(serializer.validated_data)
        return api_response("OK", "success", data)


class FieldRiskPredictionView(PredictionBaseAPIView):
    """Return a 7-day pest risk prediction for a field."""

    def get(self, request, field_id):
        if not is_manager_user(request.user):
            return api_response(
                "FORBIDDEN",
                "permission denied",
                None,
                status.HTTP_403_FORBIDDEN,
            )

        serializer = RiskPredictionQuerySerializer(data=request.query_params)
        if not serializer.is_valid():
            return api_response(
                "INVALID_ARGUMENT",
                _first_error_message(serializer.errors),
                None,
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            field = Field.objects.get(pk=field_id)
        except Field.DoesNotExist:
            return api_response(
                "FIELD_NOT_FOUND",
                "field not found",
                None,
                status.HTTP_404_NOT_FOUND,
            )
        if field.status != Field.STATUS_ACTIVE:
            return api_response(
                "FIELD_DISABLED",
                "field is disabled",
                None,
                status.HTTP_400_BAD_REQUEST,
            )

        data = build_field_risk_prediction(
            field,
            days=serializer.validated_data["days"],
        )
        return api_response("OK", "success", data)


def _first_error_message(errors):
    for messages in errors.values():
        if isinstance(messages, (list, tuple)) and messages:
            return str(messages[0])
        if isinstance(messages, dict):
            return _first_error_message(messages)
        return str(messages)
    return "invalid request"
