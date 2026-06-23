from django.db.models import Count, Q

from apps.fields.models import Field
from apps.tasks.models import Task
from apps.users.models import UserProfile
from apps.workers.models import Worker

DEFAULT_LIMIT = 20


def _normalize(value):
    return (value or '').strip().lower()


def skill_matches(skill_tags, crop_type, pest_type):
    crop = _normalize(crop_type)
    pest = _normalize(pest_type)
    if not crop and not pest:
        return False

    for tag in skill_tags or []:
        tag_norm = _normalize(str(tag))
        if not tag_norm:
            continue
        if crop and (tag_norm == crop or crop in tag_norm or tag_norm in crop):
            return True
        if pest and (tag_norm == pest or pest in tag_norm or tag_norm in pest):
            return True
    return False


def area_covers(worker_area, field_location):
    area = _normalize(worker_area)
    location = _normalize(field_location)
    if not location:
        return bool(area)
    if not area:
        return False
    return area == location or location in area or area in location


def _serialize_worker(worker):
    return {
        'user_id': worker.user_id,
        'name': worker.name,
        'skill_tags': worker.skill_tags or [],
        'status': worker.status,
        'area': worker.area or '',
        'active_tasks': worker.active_tasks,
    }


def recommend_workers(field_id, pest_type=None, task_id=None, limit=DEFAULT_LIMIT):
    field = Field.objects.get(id=field_id)

    excluded_user_ids = set()
    if task_id:
        try:
            task = Task.objects.get(id=task_id)
            if task.status == Task.STATUS_REJECTED and task.worker_id:
                excluded_user_ids.add(task.worker_id)
        except Task.DoesNotExist:
            pass

    candidates = (
        Worker.objects.filter(user__isnull=False)
        .filter(
            user__is_active=True,
            user__profile__role=UserProfile.ROLE_WORKER,
            user__profile__status=UserProfile.STATUS_ACTIVE,
        )
        .exclude(status='offline')
        .annotate(
            active_tasks=Count(
                'user__assigned_tasks',
                filter=Q(user__assigned_tasks__status__in=Task.OPEN_STATUSES),
            ),
        )
        .select_related('user')
    )

    matched = []
    for worker in candidates:
        if worker.user_id in excluded_user_ids:
            continue
        if not skill_matches(worker.skill_tags, field.crop_type, pest_type):
            continue
        if not area_covers(worker.area, field.location):
            continue
        matched.append(worker)

    matched.sort(key=lambda worker: (worker.active_tasks, worker.user_id))
    total = len(matched)
    limited = matched[:limit]
    items = [_serialize_worker(worker) for worker in limited]

    return {
        'items': items,
        'workers': items,  # 前端按 data.workers 读取;items 保留以兼容已有调用与单测
        'recommended': items[0] if items else None,
        'total': total,
    }
