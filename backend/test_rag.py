import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
sys.path.insert(0, os.path.dirname(__file__))
django.setup()

print("=" * 60)
print("1. 检查数据库表")
from apps.knowledge.models import KnowledgeDocument, KnowledgeChunk
doc_count = KnowledgeDocument.objects.count()
chunk_count = KnowledgeChunk.objects.count()
print(f"   KnowledgeDocument 行数: {doc_count}")
print(f"   KnowledgeChunk    行数: {chunk_count}")

print()
print("=" * 60)
print("2. 检查 seed.json")
from pathlib import Path
from django.conf import settings
seed_path = Path(settings.BASE_DIR) / 'data' / 'knowledge' / 'seed.json'
import json
if seed_path.exists():
    records = json.loads(seed_path.read_text(encoding='utf-8'))
    print(f"   seed.json 存在，共 {len(records)} 条记录")
else:
    print("   seed.json 不存在！")

print()
print("=" * 60)
print("3. 检查 FAISS 索引文件")
index_path = Path(settings.BASE_DIR) / 'data' / 'knowledge' / 'faiss.index'
meta_path  = Path(settings.BASE_DIR) / 'data' / 'knowledge' / 'metadata.json'
print(f"   faiss.index   存在: {index_path.exists()}")
print(f"   metadata.json 存在: {meta_path.exists()}")

print()
print("=" * 60)
print("4. 初始化 FAISS 检索器（如索引不存在则触发重建）")
from apps.knowledge.services.faiss_retriever import get_faiss_retriever
retriever = get_faiss_retriever()
print(f"   retriever.is_available: {retriever.is_available}")
if retriever.is_available:
    print(f"   索引向量数: {retriever._index.ntotal}")
    print(f"   metadata 条数: {len(retriever._metadata)}")
else:
    print(f"   不可用原因: {retriever._load_error}")

print()
print("=" * 60)
print("5. 测试向量检索")
if retriever.is_available:
    results = retriever.retrieve("稻飞虱 防治", top_k=3)
    for i, r in enumerate(results, 1):
        print(f"   [{i}] score={r['score']:.4f}  source={r.get('source','?')}")
        print(f"        text={r['text'][:60]}...")
else:
    print("   跳过（检索器不可用）")

print()
print("=" * 60)
print("6. 检查 LLM 客户端配置")
from apps.knowledge.services.llm_client import get_llm_client
llm = get_llm_client()
print(f"   llm.is_available: {llm.is_available}")
print(f"   model: {llm._model}")
print(f"   api_base: {llm._api_base}")

print()
print("=" * 60)
print("7. 端到端：调用 get_treatment_plan")
from apps.knowledge.services.treatment import get_treatment_plan, TreatmentNotFound, LowConfidenceResult
from apps.knowledge.services.faiss_retriever import RAGServiceUnavailable
try:
    plan = get_treatment_plan("brown plant hopper")
    print(f"   pest_type:        {plan.get('pest_type')}")
    print(f"   recommended_drug: {plan.get('recommended_drug')}")
    print(f"   source:           {plan.get('source')}")
    print(f"   sources count:    {len(plan.get('sources', []))}")
    for s in plan.get('sources', []):
        print(f"     - [{s.get('source')}] score={s.get('score')} excerpt={s.get('excerpt','')[:40]}")
except LowConfidenceResult:
    print("   LowConfidenceResult（置信度不足）")
except RAGServiceUnavailable:
    print("   RAGServiceUnavailable")
except TreatmentNotFound:
    print("   TreatmentNotFound（无匹配方案）")
except Exception as e:
    print(f"   异常: {type(e).__name__}: {e}")

print()
print("=" * 60)
print("完成")
