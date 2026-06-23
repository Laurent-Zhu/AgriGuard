from apps.tasks.models import Task
from apps.workers.models import Worker


def sync_worker_status_by_user_id(user_id):
    if not user_id:
        return

    try:
        worker = Worker.objects.get(user_id=user_id)
    except Worker.DoesNotExist:
        return

    if worker.status == 'offline':
        return

    has_open_tasks = Task.objects.filter(
        worker_id=user_id,
        status__in=Task.OPEN_STATUSES,
    ).exists()
    next_status = 'busy' if has_open_tasks else 'idle'
    if worker.status != next_status:
        worker.status = next_status
        worker.save(update_fields=['status', 'updated_at'])
