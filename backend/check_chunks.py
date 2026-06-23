import os, sys, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
sys.path.insert(0, os.path.dirname(__file__))
django.setup()

from apps.knowledge.models import KnowledgeDocument, KnowledgeChunk

for title in ['ToT-manual.pdf', 'FAO---FAW-Guide.pdf']:
    doc = KnowledgeDocument.objects.filter(title=title).first()
    if not doc:
        print(f'{title}: 未找到')
        continue
    chunks = KnowledgeChunk.objects.filter(document=doc)[:5]
    print(f'\n=== {title} (共 {doc.chunk_count} 块) ===')
    for c in chunks:
        print(f'  page={c.page_num} idx={c.chunk_index} len={len(c.text)} | {repr(c.text[:120])}')
