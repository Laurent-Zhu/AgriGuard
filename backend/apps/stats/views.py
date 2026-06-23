from django.db.models import Count, Q
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.tasks.models import Task


def api_response(data=None, code='OK', message='success', http_status=status.HTTP_200_OK):
    return Response(
        {
            'code': code,
            'message': message,
            'data': data,
        },
        status=http_status,
    )


class DashboardStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        stats = Task.objects.aggregate(
            total_tasks=Count('id', filter=~Q(status__in=[Task.STATUS_CANCELLED, Task.STATUS_REJECTED])),
            pending_tasks=Count('id', filter=Q(status=Task.STATUS_PENDING)),
            in_progress_tasks=Count(
                'id',
                filter=Q(status__in=[
                    Task.STATUS_ASSIGNED,
                    Task.STATUS_CONFIRMED,
                    Task.STATUS_IN_PROGRESS,
                ]),
            ),
            completed_tasks=Count('id', filter=Q(status=Task.STATUS_COMPLETED)),
        )

        stats['high_risk_fields'] = None
        return api_response(data=stats)
