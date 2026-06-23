"""Prediction service package."""

from .high_risk_action import build_high_risk_action
from .predictor import predict_field_risk
from .schemas import (
    TREND_DECLINING,
    TREND_RISING,
    TREND_STABLE,
    WARNING_MOCK_WEATHER,
    WARNING_NO_HISTORY,
    WARNING_WEATHER_MISSING,
)

__all__ = [
    "build_field_risk_prediction",
    "build_high_risk_action",
    "predict_field_risk",
]

_TREND_API_MAP = {
    TREND_RISING: "上升",
    TREND_STABLE: "平稳",
    TREND_DECLINING: "下降",
}

_LEGACY_WARNING_MAP = {
    WARNING_MOCK_WEATHER: "气象数据暂缺，未调用外部天气 API。",
    WARNING_WEATHER_MISSING: "气象数据缺失，预测基于历史识别特征推断。",
    WARNING_NO_HISTORY: "无历史识别记录，已返回降级预测结果。",
}


def build_field_risk_prediction(field, days=7, now=None):
    """
    Adapter for the HTTP view layer (0-100 score scale, Chinese trend).

    Core logic lives in ``predict_field_risk``; this function only reshapes output.
    """
    from django.utils import timezone

    from .weather import get_weather_series

    _ = now  # reserved for tests that may pass a fixed clock later
    payload = predict_field_risk(field.id, days=days)
    result = _to_api_payload(payload)

    # Ensure weather is always present even if an older worker missed payload.weather.
    if not result.get("today_weather"):
        start = timezone.localdate()
        weather = payload.get("weather") or get_weather_series(field.location, start, days)
        result.update(_format_weather_for_api(weather))

    return result


def _to_api_payload(payload: dict) -> dict:
    risk_levels = []
    for item in payload["risk_levels"]:
        score_100 = 0 if item["risk_level"] == "none" else int(round(item["score"] * 100))
        risk_levels.append(
            {
                "date": item["date"],
                "risk_level": item["risk_level"] if item["risk_level"] != "none" else "low",
                "score": max(0, min(100, score_100)),
            }
        )

    warnings = list(_legacy_warnings(payload.get("data_warnings")))

    key_factors = _to_api_key_factors(payload["key_factors"], payload.get("data_warnings"))
    weather_payload = _format_weather_for_api(payload.get("weather"))

    return {
        "field_id": payload["field_id"],
        "field_name": payload["field_name"],
        "days": payload["days"],
        "risk_levels": risk_levels,
        "trend": _TREND_API_MAP.get(payload["trend"], payload["trend"]),
        "key_factors": key_factors,
        "suggestion": payload["suggestion"] or "建议继续监测。",
        "data_warnings": warnings,
        **weather_payload,
    }


def _format_weather_for_api(weather: dict | None) -> dict:
    if not weather:
        return {"today_weather": None, "weather_daily": []}

    daily = weather.get("daily") or []
    source = "mock" if weather.get("is_mock") else "open-meteo"
    weather_daily = [
        {
            "date": item["date"],
            "temp_avg": item["temp_avg"],
            "humidity": item["humidity"],
            "rainfall_mm": item["rainfall_mm"],
        }
        for item in daily
    ]
    today_weather = None
    if weather_daily:
        today_weather = {**weather_daily[0], "source": source}
    return {
        "today_weather": today_weather,
        "weather_daily": weather_daily,
    }


def _legacy_warnings(data_warnings):
    if not data_warnings:
        return
    for warning in data_warnings:
        yield _LEGACY_WARNING_MAP.get(warning, warning)


def _to_api_key_factors(factors: list[str], data_warnings) -> list[str]:
    if data_warnings and WARNING_NO_HISTORY in data_warnings:
        return ["近 30 天无历史识别记录，按低风险降级评估。"]

    readable = []
    pest_names = []
    for factor in factors:
        if factor.startswith("recognition_count="):
            count = factor.split("=", 1)[1]
            readable.append(f"近 30 天出现 {count} 条虫害识别记录。")
        elif factor.startswith("past_30d_") and "_ratio=" in factor:
            pest = factor.replace("past_30d_", "").split("_ratio=", 1)[0]
            pest_names.append(pest)
        elif factor.startswith("avg_confidence="):
            readable.append("历史识别记录平均置信度较高。")
        elif factor.startswith("recent_recognition_boost="):
            readable.append("最近 7 天内存在虫害识别记录。")

    if pest_names:
        readable.append(f"识别虫害类型包括：{'、'.join(pest_names[:3])}。")

    if not readable:
        readable.append("基于近 30 天识别特征进行规则评估。")
    return readable[:6]
