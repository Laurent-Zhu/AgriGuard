from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.fields.models import Field
from apps.tasks.models import Task
from apps.workers.models import Worker

from ..models import Log


class LogServiceError(Exception):
    """日志服务层业务异常"""


class LogValidationError(LogServiceError):
    """参数校验失败"""


class LogService:
    @staticmethod
    def create_from_task(
        task_id,
        worker_id,
        field_id,
        pest_type,
        drug_used,
        dosage_actual,
        photos,
        note,
    ) -> int:
        """根据任务完成信息创建作业日志，同一 task_id 幂等返回已有 log_id。"""
        LogService._validate_photos(photos)

        existing = Log.objects.filter(task_id=task_id).first()
        if existing is not None:
            return existing.id

        try:
            task = Task.objects.get(id=task_id)
        except Task.DoesNotExist as exc:
            raise LogValidationError(f'task_id {task_id} does not exist') from exc

        try:
            worker = Worker.objects.get(id=worker_id)
        except Worker.DoesNotExist as exc:
            raise LogValidationError(f'worker_id {worker_id} does not exist') from exc

        try:
            field = Field.objects.get(id=field_id)
        except Field.DoesNotExist as exc:
            raise LogValidationError(f'field_id {field_id} does not exist') from exc

        try:
            with transaction.atomic():
                log = Log.objects.create(
                    task=task,
                    worker=worker,
                    worker_name=worker.name,
                    field=field,
                    pest_type=pest_type,
                    operation_time=timezone.now(),
                    drug_used=drug_used,
                    dosage_actual=dosage_actual,
                    photos=photos,
                    note=note or '',
                )
        except IntegrityError:
            existing = Log.objects.filter(task_id=task_id).first()
            if existing is not None:
                return existing.id
            raise

        return log.id

    @staticmethod
    def _validate_photos(photos):
        if not isinstance(photos, list):
            raise LogValidationError('photos must be a list of URLs')
        if not 1 <= len(photos) <= 5:
            raise LogValidationError('photos must contain 1 to 5 URLs')
        for url in photos:
            if not isinstance(url, str) or not url.strip():
                raise LogValidationError('each photo must be a non-empty URL string')
