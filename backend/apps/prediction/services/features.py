"""Aggregate RecognitionResult features for the last N days."""

from datetime import timedelta

from django.utils import timezone

from apps.recognition.models import Image, RecognitionResult
from apps.tasks.models import Task

from .schemas import HISTORY_WINDOW_DAYS


def build_field_features(field_id: int, window_days: int = HISTORY_WINDOW_DAYS, now=None) -> dict:
    """
    Aggregate pest recognition features for a field.

    Returns a feature dict. When no records exist, ``empty`` is True.
    """
    now = now or timezone.now()
    window_start = now - timedelta(days=window_days)

    results = (
        RecognitionResult.objects.filter(
            image__field_id=field_id,
            recognition_time__gte=window_start,
            image__status=Image.STATUS_COMPLETED,
        )
        .select_related("image")
        .order_by("-recognition_time")
    )

    records = list(results)
    if not records:
        return {
            "empty": True,
            "field_id": field_id,
            "window_days": window_days,
            "recognition_count": 0,
            "pest_freq": {},
            "pest_ratio": {},
            "avg_confidence": 0.0,
            "days_since_last": None,
            "active_days": 0,
            "open_task_count": _open_task_count(field_id),
        }

    pest_records = [record for record in records if record.pest_type]
    recognition_count = len(pest_records)
    pest_freq: dict[str, int] = {}
    for record in pest_records:
        pest_freq[record.pest_type] = pest_freq.get(record.pest_type, 0) + 1

    pest_ratio = {
        pest: round(count / recognition_count, 4) if recognition_count else 0.0
        for pest, count in pest_freq.items()
    }

    confidences = [float(record.confidence or 0) for record in pest_records]
    avg_confidence = round(sum(confidences) / len(confidences), 4) if confidences else 0.0

    latest_time = max(record.recognition_time for record in records)
    days_since_last = max((now - latest_time).days, 0)

    active_days = len({record.recognition_time.date() for record in records})

    top_pest = max(pest_freq, key=pest_freq.get) if pest_freq else None

    return {
        "empty": False,
        "field_id": field_id,
        "window_days": window_days,
        "recognition_count": recognition_count,
        "pest_freq": pest_freq,
        "pest_ratio": pest_ratio,
        "avg_confidence": avg_confidence,
        "days_since_last": days_since_last,
        "active_days": active_days,
        "top_pest": top_pest,
        "open_task_count": _open_task_count(field_id),
    }


def _open_task_count(field_id: int) -> int:
    return Task.objects.filter(field_id=field_id, status__in=Task.OPEN_STATUSES).count()
