"""SRS 5.15 / T-PR-001-1 prediction output structures."""

RISK_LEVELS = ("low", "medium", "high", "critical")
RISK_LEVEL_NONE = "none"
TREND_RISING = "rising"
TREND_STABLE = "stable"
TREND_DECLINING = "declining"
TREND_VALUES = (TREND_RISING, TREND_STABLE, TREND_DECLINING)

DEFAULT_DAYS = 7
HISTORY_WINDOW_DAYS = 30

WARNING_NO_HISTORY = "该地块近 30 天无识别记录，暂无风险预测依据"
WARNING_MOCK_WEATHER = "气象数据为模拟值，置信度可能偏低"
WARNING_WEATHER_MISSING = "气象数据缺失，预测基于历史识别特征推断"


def risk_level_for_score(score: float, thresholds: dict) -> str:
    """Map a 0-1 score to low/medium/high/critical."""
    if score <= thresholds["low"]:
        return "low"
    if score <= thresholds["medium"]:
        return "medium"
    if score <= thresholds["high"]:
        return "high"
    return "critical"


def clamp_score(score: float) -> float:
    return max(0.0, min(1.0, round(score, 4)))


def empty_risk_levels(days: int, start_date) -> list[dict]:
    from datetime import timedelta

    return [
        {
            "date": (start_date + timedelta(days=index)).isoformat(),
            "risk_level": RISK_LEVEL_NONE,
            "score": 0.0,
        }
        for index in range(days)
    ]


def assemble_prediction(
    *,
    field_id: int,
    field_name: str,
    days: int,
    risk_levels: list[dict],
    trend: str,
    key_factors: list[str],
    suggestion: str | None,
    data_warnings: list[str] | None,
    weather: dict | None = None,
) -> dict:
    return {
        "field_id": field_id,
        "field_name": field_name,
        "days": days,
        "risk_levels": risk_levels,
        "trend": trend,
        "key_factors": key_factors,
        "suggestion": suggestion,
        "data_warnings": data_warnings or None,
        "weather": weather,
    }
