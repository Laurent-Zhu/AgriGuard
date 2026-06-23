"""Rule-based field risk prediction engine."""

from datetime import timedelta

from django.utils import timezone

from apps.fields.models import Field

from .features import build_field_features
from .schemas import (
    DEFAULT_DAYS,
    RISK_LEVEL_NONE,
    TREND_DECLINING,
    TREND_RISING,
    TREND_STABLE,
    WARNING_MOCK_WEATHER,
    WARNING_NO_HISTORY,
    WARNING_WEATHER_MISSING,
    assemble_prediction,
    clamp_score,
    empty_risk_levels,
    risk_level_for_score,
)
from .weather import get_weather_series, load_thresholds


def predict_field_risk(field_id: int, days: int = DEFAULT_DAYS) -> dict:
    """
    Predict pest risk for a field over the next ``days`` days.

    Output aligns with SRS 5.15 / T-PR-001-1 service contract.
    """
    field = Field.objects.get(pk=field_id)
    now = timezone.now()
    today = now.date()
    thresholds = load_thresholds()
    features = build_field_features(field_id, now=now)
    weather = get_weather_series(field.location, today, days)

    data_warnings: list[str] = []
    if weather["is_mock"]:
        data_warnings.append(WARNING_MOCK_WEATHER)
    if weather["degraded"]:
        data_warnings.append(WARNING_WEATHER_MISSING)

    if features["empty"]:
        data_warnings.append(WARNING_NO_HISTORY)
        return assemble_prediction(
            field_id=field.id,
            field_name=field.field_name,
            days=days,
            risk_levels=empty_risk_levels(days, today),
            trend=TREND_STABLE,
            key_factors=["no_recognition_history_30d=1"],
            suggestion=None,
            data_warnings=data_warnings,
            weather=weather,
        )

    base_score, factor_contributions = _score_features(features, thresholds)
    risk_levels = _build_daily_risk_levels(
        base_score=base_score,
        days=days,
        start_date=today,
        weather_daily=weather["daily"],
        thresholds=thresholds,
    )
    trend = _calculate_trend(risk_levels)
    key_factors = _format_key_factors(factor_contributions, thresholds)
    highest = max(risk_levels, key=lambda item: item["score"])
    suggestion = _build_suggestion(highest["risk_level"], features.get("top_pest"))

    return assemble_prediction(
        field_id=field.id,
        field_name=field.field_name,
        days=days,
        risk_levels=risk_levels,
        trend=trend,
        key_factors=key_factors,
        suggestion=suggestion,
        data_warnings=data_warnings or None,
        weather=weather,
    )


def _score_features(features: dict, thresholds: dict) -> tuple[float, list[tuple[str, float]]]:
    weights = thresholds["feature_weights"]
    pest_weights = thresholds["pest_weights"]

    count_score = min(
        features["recognition_count"] * weights["count_per_record"],
        weights["count_cap"],
    )
    confidence_score = min(features["avg_confidence"] * weights["confidence_cap"], weights["confidence_cap"])

    recency_score = 0.0
    days_since = features["days_since_last"]
    if days_since is not None:
        if days_since <= 3:
            recency_score = weights["recency_3d"]
        elif days_since <= 7:
            recency_score = weights["recency_7d"]

    diversity_score = min(len(features["pest_freq"]) * 0.03, weights["diversity_cap"])
    active_score = min(features["active_days"] * 0.02, weights["active_days_cap"])

    pest_pressure = 0.0
    pest_factors: list[tuple[str, float]] = []
    for pest, ratio in sorted(features["pest_ratio"].items(), key=lambda item: item[1], reverse=True):
        weight = pest_weights.get(pest, 0.75)
        contribution = round(ratio * weight * 0.25, 4)
        pest_pressure += contribution
        pest_factors.append((f"past_30d_{pest}_ratio={ratio:.2f}", contribution))

    task_boost = min(features["open_task_count"] * 0.03, 0.06)

    components = [
        (f"recognition_count={features['recognition_count']}", count_score),
        ("avg_confidence", confidence_score),
        ("recency", recency_score),
        ("pest_diversity", diversity_score),
        ("active_days", active_score),
        ("open_tasks", task_boost),
        *pest_factors,
    ]
    total = sum(value for _, value in components[:6]) + pest_pressure
    return clamp_score(total), sorted(components, key=lambda item: item[1], reverse=True)


def _weather_boost(day_weather: dict, thresholds: dict) -> float:
    cfg = thresholds["weather"]
    boost = 0.0
    if day_weather["humidity"] >= cfg["high_humidity_pct"]:
        boost += cfg["humidity_boost"]
    if day_weather["rainfall_mm"] >= cfg["heavy_rainfall_mm"]:
        boost += cfg["rainfall_boost"]
    if day_weather["temp_avg"] >= cfg["warm_temp_c"]:
        boost += cfg["warmth_boost"]
    return boost


def _build_daily_risk_levels(
    *,
    base_score: float,
    days: int,
    start_date,
    weather_daily: list[dict],
    thresholds: dict,
) -> list[dict]:
    increment = thresholds.get("daily_trend_increment", 0.015)
    score_thresholds = thresholds["score_thresholds"]
    risk_levels = []

    for index in range(days):
        weather = weather_daily[index] if index < len(weather_daily) else weather_daily[-1]
        score = clamp_score(base_score + index * increment + _weather_boost(weather, thresholds))
        risk_levels.append(
            {
                "date": (start_date + timedelta(days=index)).isoformat(),
                "risk_level": risk_level_for_score(score, score_thresholds),
                "score": score,
            }
        )
    return risk_levels


def _calculate_trend(risk_levels: list[dict]) -> str:
    if len(risk_levels) < 7:
        first_avg = sum(item["score"] for item in risk_levels[: max(1, len(risk_levels) // 2)]) / max(
            1, len(risk_levels) // 2
        )
        second_avg = sum(item["score"] for item in risk_levels[len(risk_levels) // 2 :]) / max(
            1, len(risk_levels) - len(risk_levels) // 2
        )
    else:
        first_avg = sum(item["score"] for item in risk_levels[:3]) / 3
        second_avg = sum(item["score"] for item in risk_levels[4:]) / 3

    delta = second_avg - first_avg
    if delta > 0.03:
        return TREND_RISING
    if delta < -0.03:
        return TREND_DECLINING
    return TREND_STABLE


def _format_key_factors(contributions: list[tuple[str, float]], thresholds: dict) -> list[str]:
    factors = []
    for name, value in contributions:
        if name.startswith("past_30d_") or name.startswith("recognition_count="):
            factors.append(name)
            continue
        if value <= 0:
            continue
        if name == "recency":
            factors.append(f"recent_recognition_boost={value:.2f}")
        elif name == "avg_confidence":
            factors.append(f"avg_confidence={value:.2f}")
        elif name == "pest_diversity":
            factors.append(f"pest_diversity_score={value:.2f}")
        elif name == "active_days":
            factors.append(f"active_days_score={value:.2f}")
        elif name == "open_tasks":
            factors.append(f"open_task_boost={value:.2f}")

    if not factors:
        factors.append("baseline_risk=0.10")
    return factors[:6]


def _build_suggestion(risk_level: str, top_pest: str | None) -> str | None:
    pest_label = top_pest or "目标害虫"
    if risk_level == "critical":
        return f"建议立即针对{pest_label}安排紧急防治任务，并加强田间巡查。"
    if risk_level == "high":
        return f"建议提前安排{pest_label}防治，可创建防治任务。"
    if risk_level == "medium":
        return f"建议持续监测{pest_label}发生情况，必要时启动防治。"
    return None
