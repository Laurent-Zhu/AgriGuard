import os
import uuid

from django.conf import settings
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.logs.services.log_service import LogService
from apps.users.models import UserProfile
from apps.workers.models import Worker

from ..models import Task
from .worker_status import sync_worker_status_by_user_id

MAX_PHOTO_BYTES = 5242880
ALLOWED_CONTENT_TYPES = {'image/jpeg', 'image/png'}
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png'}


class TaskCompleteError(Exception):
    def __init__(self, code, message, http_status):
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(message)


def _validate_photo_file(uploaded_file):
    content_type = getattr(uploaded_file, 'content_type', '') or ''
    extension = os.path.splitext(getattr(uploaded_file, 'name', ''))[1].lower()

    if content_type not in ALLOWED_CONTENT_TYPES and extension not in ALLOWED_EXTENSIONS:
        raise TaskCompleteError(
            'UNSUPPORTED_MEDIA_TYPE',
            'Only jpg/jpeg/png images are supported',
            415,
        )

    if uploaded_file.size > MAX_PHOTO_BYTES:
        raise TaskCompleteError(
            'FILE_TOO_LARGE',
            'Image exceeds size limit',
            413,
        )


def _save_photos(request, task_id, photos):
    photo_urls = []
    for uploaded_file in photos:
        _validate_photo_file(uploaded_file)
        extension = os.path.splitext(uploaded_file.name)[1].lower() or '.jpg'
        filename = f'{uuid.uuid4().hex}{extension}'
        saved_path = default_storage.save(f'tasks/{task_id}/{filename}', uploaded_file)
        photo_urls.append(request.build_absolute_uri(f'{settings.MEDIA_URL}{saved_path}'))
    return photo_urls


def complete_task(*, request, task_id, drug_used, dosage_actual, note, photos, version, user_role):
    if user_role != UserProfile.ROLE_WORKER:
        raise TaskCompleteError('FORBIDDEN', 'permission denied', 403)

    try:
        task = Task.objects.get(pk=task_id)
    except Task.DoesNotExist as exc:
        raise TaskCompleteError('TASK_NOT_FOUND', 'task not found', 404) from exc

    if task.worker_id != request.user.id:
        raise TaskCompleteError('FORBIDDEN', 'permission denied', 403)

    if task.status != Task.STATUS_IN_PROGRESS:
        raise TaskCompleteError(
            'TASK_STATE_CONFLICT',
            'task status is not in_progress',
            409,
        )

    if task.version != version:
        raise TaskCompleteError(
            'VERSION_CONFLICT',
            'task version conflict',
            409,
        )

    if not photos:
        raise TaskCompleteError('PHOTO_REQUIRED', 'photos are required', 400)

    if not 1 <= len(photos) <= 5:
        raise TaskCompleteError('INVALID_PHOTOS', 'photos must contain 1 to 5 files', 400)

    try:
        worker = Worker.objects.get(user_id=task.worker_id)
    except Worker.DoesNotExist as exc:
        raise TaskCompleteError(
            'WORKER_NOT_FOUND',
            '该用户尚未关联工人档案',
            400,
        ) from exc

    photo_urls = _save_photos(request, task_id, photos)

    completed_at = timezone.now()
    updated_count = Task.objects.filter(
        pk=task_id,
        version=version,
        status=Task.STATUS_IN_PROGRESS,
    ).update(
        status=Task.STATUS_COMPLETED,
        version=version + 1,
        updated_at=completed_at,
    )
    if updated_count == 0:
        raise TaskCompleteError(
            'VERSION_CONFLICT',
            'task version conflict',
            409,
        )
    sync_worker_status_by_user_id(task.worker_id)

    log_id = LogService.create_from_task(
        task_id=task.id,
        worker_id=worker.id,
        field_id=task.field_id,
        pest_type=task.pest_type,
        drug_used=drug_used,
        dosage_actual=dosage_actual,
        photos=photo_urls,
        note=note or '',
    )

    return {
        'task_id': task.id,
        'status': Task.STATUS_COMPLETED,
        'log_id': log_id,
        'updated_at': completed_at.isoformat(),
    }
