from django.db.models import Count, Q

from apps.tasks.models import Task


def annotate_open_task_count(queryset):
    return queryset.annotate(
        task_count=Count('tasks', filter=Q(tasks__status__in=Task.OPEN_STATUSES)),
    )
