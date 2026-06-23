import os

from django.db.models import Q
from rest_framework import permissions, status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.recognition.pest_names import get_english_pest_names
from apps.users.permissions import IsActiveManager

from .models import KnowledgeDocument, PestType, Treatment
from .serializers import KnowledgeDocumentSerializer, TreatmentPlanSerializer, TreatmentSerializer
from .services import (
    LowConfidenceResult,
    RAGServiceUnavailable,
    TreatmentNotFound,
    get_treatment_plan,
)

_AUTH = [JWTAuthentication]
_PERM_MANAGER = [permissions.IsAuthenticated, IsActiveManager]  # 管理操作：仅管理员
_PERM_USER = [permissions.IsAuthenticated]                      # 查询接口：所有登录用户


def success(data, message="success", http_status=status.HTTP_200_OK):
    return Response(
        {"code": "OK", "message": message, "data": data},
        status=http_status,
    )


def error(code, message, http_status, data=None):
    return Response(
        {"code": code, "message": message, "data": data},
        status=http_status,
    )


def validation_error(serializer):
    return error(
        "VALIDATION_ERROR",
        "请求字段校验失败",
        status.HTTP_400_BAD_REQUEST,
        serializer.errors,
    )


@api_view(["GET", "POST"])
@authentication_classes(_AUTH)
@permission_classes(_PERM_MANAGER)
def knowledge_collection(request):
    if request.method == "GET":
        queryset = Treatment.objects.all()

        include_inactive = request.query_params.get("include_inactive") == "true"
        if not include_inactive:
            queryset = queryset.filter(is_active=True)

        pest_type = request.query_params.get("pest_type")
        keyword = request.query_params.get("keyword")
        if keyword:
            kw = keyword.strip()
            # 库内 pest_type 存英文，用户多以中文搜索：把中文关键词翻译成英文虫害名一并匹配
            cond = Q(pest_type__icontains=kw) | Q(recommended_drug__icontains=kw)
            for en in get_english_pest_names(kw):
                cond |= Q(pest_type__icontains=en)
            queryset = queryset.filter(cond)
        elif pest_type:
            pt = pest_type.strip()
            cond = Q(pest_type__icontains=pt)
            for en in get_english_pest_names(pt):
                cond |= Q(pest_type__icontains=en)
            queryset = queryset.filter(cond)

        page = max(int(request.query_params.get("page", 1)), 1)
        page_size = max(int(request.query_params.get("page_size", 20)), 1)
        total = queryset.count()
        start = (page - 1) * page_size
        end = start + page_size
        serializer = TreatmentSerializer(queryset[start:end], many=True)

        return success(
            {
                "items": serializer.data,
                "page": page,
                "page_size": page_size,
                "total": total,
            }
        )

    serializer = TreatmentSerializer(data=request.data)
    if not serializer.is_valid():
        return validation_error(serializer)

    treatment = serializer.save()
    return success(
        TreatmentSerializer(treatment).data,
        http_status=status.HTTP_201_CREATED,
    )


@api_view(["PUT", "DELETE"])
@authentication_classes(_AUTH)
@permission_classes(_PERM_MANAGER)
def knowledge_detail(request, treatment_id):
    try:
        treatment = Treatment.objects.get(treatment_id=treatment_id)
    except Treatment.DoesNotExist:
        return error(
            "KNOWLEDGE_NOT_FOUND",
            "防治知识库条目不存在",
            status.HTTP_404_NOT_FOUND,
        )

    if request.method == "PUT":
        serializer = TreatmentSerializer(treatment, data=request.data)
        if not serializer.is_valid():
            return validation_error(serializer)
        treatment = serializer.save()
        return success(TreatmentSerializer(treatment).data)

    treatment.is_active = False
    treatment.save(update_fields=["is_active", "updated_at"])
    return success(TreatmentSerializer(treatment).data)


@api_view(["GET"])
@authentication_classes(_AUTH)
@permission_classes(_PERM_USER)
def pest_type_list(request):
    """GET /api/v1/pests — 返回所有 YOLO 类别的英文/中文名映射。"""
    pests = PestType.objects.all().values("yolo_class_id", "en_name", "zh_name")
    return success({"items": list(pests), "total": len(pests)})


@api_view(["GET"])
@authentication_classes(_AUTH)
@permission_classes(_PERM_USER)
def treatment_by_pest_type(request, pest_type):
    result_id = request.query_params.get("result_id")
    parsed_result_id = None
    if result_id is not None and str(result_id).strip() != "":
        try:
            parsed_result_id = int(result_id)
        except (TypeError, ValueError):
            return error(
                "VALIDATION_ERROR",
                "result_id 必须为整数",
                status.HTTP_400_BAD_REQUEST,
            )

    try:
        plan = get_treatment_plan(pest_type, result_id=parsed_result_id)
    except LowConfidenceResult:
        return error(
            "LOW_CONFIDENCE_RESULT",
            "识别置信度不足，无法生成可靠防治方案",
            status.HTTP_409_CONFLICT,
        )
    except RAGServiceUnavailable:
        return error(
            "RAG_SERVICE_UNAVAILABLE",
            "方案生成服务暂不可用",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    except TreatmentNotFound:
        return error(
            "TREATMENT_NOT_FOUND",
            "暂无该虫害的可靠防治方案，建议咨询当地农技站",
            status.HTTP_404_NOT_FOUND,
        )

    serializer = TreatmentPlanSerializer(plan)
    return success(serializer.data)


def _invalidate_faiss():
    from django.conf import settings
    from pathlib import Path
    from .services.faiss_retriever import reset_faiss_retriever

    data_dir = Path(settings.BASE_DIR) / 'data' / 'knowledge'
    for fname in ('faiss.index', 'metadata.json'):
        p = data_dir / fname
        if p.exists():
            p.unlink()
    reset_faiss_retriever()


@api_view(['GET', 'POST'])
@authentication_classes(_AUTH)
@permission_classes(_PERM_MANAGER)
def document_collection(request):
    if request.method == 'GET':
        docs = KnowledgeDocument.objects.filter(is_active=True)
        return success({
            'items': KnowledgeDocumentSerializer(docs, many=True).data,
            'total': docs.count(),
        })

    # POST — upload one or more documents
    files = request.FILES.getlist('file')
    if not files:
        return error('VALIDATION_ERROR', '请上传文件', status.HTTP_400_BAD_REQUEST)

    source_label = (request.data.get('source_label') or '').strip()

    from .services.document_processor import extract_and_chunk
    from .models import KnowledgeChunk

    created = []
    errors = []
    for file_obj in files:
        filename = file_obj.name
        suffix = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
        if suffix not in ('pdf', 'txt', 'md'):
            errors.append(f'{filename}：不支持的文件类型')
            continue
        try:
            chunks = extract_and_chunk(file_obj, filename)
        except Exception as exc:
            errors.append(f'{filename}：解析失败（{exc}）')
            continue
        if not chunks:
            errors.append(f'{filename}：文件内容为空')
            continue
        doc = KnowledgeDocument.objects.create(
            title=filename,
            source_label=source_label,
            file_size=file_obj.size,
            chunk_count=len(chunks),
        )
        KnowledgeChunk.objects.bulk_create([
            KnowledgeChunk(
                document=doc,
                text=c['text'],
                page_num=c['page_num'],
                chunk_index=c['chunk_index'],
            )
            for c in chunks
        ])
        created.append(doc)

    if not created:
        return error('PROCESS_ERROR', '所有文件均导入失败：' + '；'.join(errors), status.HTTP_422_UNPROCESSABLE_ENTITY)

    _invalidate_faiss()

    return success(
        {
            'items': KnowledgeDocumentSerializer(created, many=True).data,
            'errors': errors,
        },
        http_status=status.HTTP_201_CREATED,
    )


@api_view(['DELETE'])
@authentication_classes(_AUTH)
@permission_classes(_PERM_MANAGER)
def document_detail(request, doc_id):
    try:
        doc = KnowledgeDocument.objects.get(doc_id=doc_id, is_active=True)
    except KnowledgeDocument.DoesNotExist:
        return error('DOCUMENT_NOT_FOUND', '文档不存在', status.HTTP_404_NOT_FOUND)

    doc.is_active = False
    doc.save(update_fields=['is_active'])

    _invalidate_faiss()

    return success(None, message='deleted')
