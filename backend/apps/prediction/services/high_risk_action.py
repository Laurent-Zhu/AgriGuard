"""High-risk action suggestions (T-PR-003-1 contract)."""

HIGH_RISK_LEVEL = "high"
CRITICAL_RISK_LEVEL = "critical"
HIGH_RISK_URGENT_SCORE = 85


def build_high_risk_action(payload):
    risk_level = payload["risk_level"]
    risk_score = payload["risk_score"]
    field_id = payload["field_id"]
    pest_type = payload["pest_type"]
    factors = payload.get("factors") or []

    triggered = risk_level in (HIGH_RISK_LEVEL, CRITICAL_RISK_LEVEL)
    reasons = _build_reasons(risk_level, risk_score, factors)

    if not triggered:
        return {
            "triggered": False,
            "risk_level": risk_level,
            "risk_score": risk_score,
            "action_level": "none",
            "suggestion": "当前风险未达到高风险触发条件，建议继续监测。",
            "reasons": reasons,
            "task_prefill": None,
        }

    action_level = "urgent_task" if risk_level == CRITICAL_RISK_LEVEL else "suggest_task"
    priority = (
        "urgent"
        if risk_level == CRITICAL_RISK_LEVEL or risk_score >= HIGH_RISK_URGENT_SCORE
        else "normal"
    )
    suggestion = _build_suggestion(risk_level, pest_type, priority)
    description = _build_task_description(risk_level, risk_score, pest_type, factors)

    return {
        "triggered": True,
        "risk_level": risk_level,
        "risk_score": risk_score,
        "action_level": action_level,
        "suggestion": suggestion,
        "reasons": reasons,
        "task_prefill": {
            "field_id": field_id,
            "pest_type": pest_type,
            "priority": priority,
            "description": description,
        },
    }


def _build_reasons(risk_level, risk_score, factors):
    reasons = [
        f"风险等级为 {risk_level}",
        f"风险评分为 {risk_score:g}",
    ]
    reasons.extend(factors)
    return reasons


def _build_suggestion(risk_level, pest_type, priority):
    if risk_level == CRITICAL_RISK_LEVEL:
        return f"{pest_type} 已达到极高风险，建议立即创建紧急防治任务。"
    if priority == "urgent":
        return f"{pest_type} 已达到高风险且评分较高，建议优先创建紧急防治任务。"
    return f"{pest_type} 已达到高风险，建议创建防治任务并安排现场核查。"


def _build_task_description(risk_level, risk_score, pest_type, factors):
    factor_text = "；".join(factors) if factors else "暂无额外风险因子"
    return (
        f"{pest_type} 风险等级为 {risk_level}，风险评分 {risk_score:g}。"
        f"触发因素：{factor_text}。请根据现场情况安排防治。"
    )
