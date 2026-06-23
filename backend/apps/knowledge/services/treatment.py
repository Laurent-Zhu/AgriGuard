import json
from decimal import Decimal
from pathlib import Path

from django.conf import settings

from apps.recognition.models import RecognitionResult

from .faiss_retriever import RAGServiceUnavailable, get_faiss_retriever, reset_faiss_retriever
from .llm_client import LLMServiceUnavailable, get_llm_client, reset_llm_client

REQUIRED_FIELDS = [
    'pest_type',
    'recommended_drug',
    'dosage',
    'frequency',
    'safety_tips',
    'source',
]

CONFIDENCE_THRESHOLD = Decimal('0.8')
EXCERPT_MAX_LENGTH = 200


class TreatmentNotFound(Exception):
    pass


class LowConfidenceResult(Exception):
    pass


def _is_valid_plan(data: dict | None) -> bool:
    if not data:
        return False
    for field in REQUIRED_FIELDS:
        value = data.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            return False
    return True


def _short_excerpt(text: str) -> str:
    text = ' '.join(str(text or '').split())
    if len(text) <= EXCERPT_MAX_LENGTH:
        return text
    return f'{text[:EXCERPT_MAX_LENGTH]}...'


def _source_from_context(context: dict) -> dict:
    return {
        'source': str(context.get('source') or '未知来源').strip(),
        'pest_type': str(context.get('pest_type') or '').strip(),
        'score': context.get('score'),
        'excerpt': _short_excerpt(context.get('text') or ''),
    }


def _sources_from_contexts(contexts: list[dict]) -> list[dict]:
    sources = []
    seen = set()
    for context in contexts:
        source = str(context.get('source') or '').strip()
        if not source or source in seen:
            continue
        seen.add(source)
        sources.append(_source_from_context(context))
    return sources


def _db_excerpt(data: dict) -> str:
    display = data.get('zh_name') or data['pest_type']
    text = (
        f"{display}推荐使用{data['recommended_drug']}，"
        f"剂量为{data['dosage']}，频次为{data['frequency']}。"
        f"安全提示：{data['safety_tips']}"
    )
    return _short_excerpt(text)


def _sources_from_db_plan(data: dict) -> list[dict]:
    return [
        {
            'source': data['source'],
            'pest_type': data['pest_type'],
            'score': None,
            'excerpt': _db_excerpt(data),
        }
    ]


def _normalize_plan(data: dict, pest_type: str) -> dict:
    plan = {
        'pest_type': (data.get('pest_type') or pest_type).strip(),
        'zh_name': (data.get('zh_name') or '').strip(),
        'recommended_drug': data['recommended_drug'].strip(),
        'dosage': data['dosage'].strip(),
        'frequency': data['frequency'].strip(),
        'safety_tips': data['safety_tips'].strip(),
        'source': data['source'].strip(),
    }
    plan['sources'] = data.get('sources') or _sources_from_db_plan(plan)
    return plan


def _db_exact_match(pest_type: str) -> dict | None:
    from apps.knowledge.models import Treatment
    from django.db.models import Q

    # 支持英文名（YOLO 输出）、中文名（mock/旧数据）、en_name 字段三路查找
    qs = (
        Treatment.objects.filter(
            Q(pest_type=pest_type) | Q(zh_name=pest_type) | Q(en_name=pest_type),
            is_active=True,
        )
        .exclude(recommended_drug='')
        .exclude(dosage='')
        .exclude(frequency='')
        .exclude(safety_tips='')
    )
    treatment = qs.first()
    if not treatment:
        return None
    return _normalize_plan(
        {
            'pest_type': treatment.pest_type,
            'zh_name': treatment.zh_name or '',
            'recommended_drug': treatment.recommended_drug,
            'dosage': treatment.dosage,
            'frequency': treatment.frequency,
            'safety_tips': treatment.safety_tips,
            'source': treatment.source,
        },
        pest_type,
    )


def _data_dir() -> Path:
    import os

    configured = os.getenv('FAISS_INDEX_PATH', '')
    if configured:
        return Path(configured).parent
    return Path(settings.BASE_DIR) / 'data' / 'knowledge'


def _pest_in_knowledge_base(pest_type: str) -> bool:
    seed_path = _data_dir() / 'seed.json'
    if not seed_path.exists():
        return False
    with seed_path.open(encoding='utf-8') as f:
        records = json.load(f)
    return any(r.get('pest_type') == pest_type for r in records)


def _has_local_treatment_record(pest_type: str) -> bool:
    from apps.knowledge.models import Treatment

    return Treatment.objects.filter(pest_type=pest_type, is_active=True).exists()


def _validate_result_id(result_id: int) -> None:
    try:
        result = RecognitionResult.objects.get(pk=result_id)
    except RecognitionResult.DoesNotExist:
        return

    confidence = Decimal(str(result.confidence))
    if confidence < CONFIDENCE_THRESHOLD:
        raise LowConfidenceResult()


def _db_contexts_for_llm() -> list[dict]:
    """当 FAISS 不可用时，将 DB 中已有防治记录作为 LLM 上下文。"""
    from apps.knowledge.models import Treatment

    treatments = (
        Treatment.objects.filter(is_active=True)
        .exclude(recommended_drug='')
        .exclude(dosage='')
        [:20]
    )
    contexts = []
    for t in treatments:
        display = t.zh_name or t.pest_type
        text = (
            f"[虫害: {display}] 推荐药剂：{t.recommended_drug}，"
            f"用法：{t.dosage}，频次：{t.frequency}。"
            f"安全提示：{t.safety_tips}。资料来源：{t.source}"
        )
        contexts.append({
            'text': text,
            'source': t.source,
            'pest_type': display,
            'score': None,
        })
    return contexts


def _generate_via_rag(pest_type: str) -> tuple[dict | None, bool]:
    """
    优先用 FAISS 检索上下文；FAISS 不可用时降级为 DB 全量上下文；
    LLM 不可用则返回 (None, False) 由 DB 精确匹配兜底。
    """
    retriever = get_faiss_retriever()
    llm = get_llm_client()

    if not llm.is_available:
        return None, not retriever.is_available

    contexts: list[dict] = []
    rag_unavailable = False

    if retriever.is_available:
        try:
            contexts = retriever.retrieve(pest_type)
        except RAGServiceUnavailable:
            rag_unavailable = True
    else:
        rag_unavailable = True

    # FAISS 不可用时降级：用 DB 记录作为 LLM 上下文
    if not contexts:
        contexts = _db_contexts_for_llm()

    if not contexts:
        return None, rag_unavailable

    try:
        plan = llm.generate_treatment(pest_type, contexts)
    except LLMServiceUnavailable:
        return None, rag_unavailable

    if _is_valid_plan(plan):
        plan = dict(plan)
        plan['sources'] = _sources_from_contexts(contexts)
        return _normalize_plan(plan, pest_type), False
    return None, rag_unavailable


def get_treatment_plan(pest_type: str, result_id: int | None = None) -> dict:
    pest_type = pest_type.strip()
    if not pest_type:
        raise TreatmentNotFound()

    if result_id is not None:
        _validate_result_id(result_id)

    plan, rag_unavailable = _generate_via_rag(pest_type)
    if _is_valid_plan(plan):
        return plan

    db_plan = _db_exact_match(pest_type)
    if _is_valid_plan(db_plan):
        return db_plan

    from apps.knowledge.models import Treatment

    if Treatment.objects.filter(pest_type=pest_type, is_active=False).exists():
        raise TreatmentNotFound()

    if _has_local_treatment_record(pest_type):
        raise TreatmentNotFound()

    if rag_unavailable and _pest_in_knowledge_base(pest_type):
        raise RAGServiceUnavailable()
    raise TreatmentNotFound()


def reset_treatment_service():
    reset_faiss_retriever()
    reset_llm_client()
