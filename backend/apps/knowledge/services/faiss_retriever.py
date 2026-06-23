import json
import os
from pathlib import Path

from django.conf import settings

DEFAULT_MODEL = 'paraphrase-multilingual-MiniLM-L12-v2'


class RAGServiceUnavailable(Exception):
    """FAISS 索引或嵌入模型不可用。"""


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


def _data_dir() -> Path:
    configured = os.getenv('FAISS_INDEX_PATH', '')
    if configured:
        return Path(configured).parent
    return Path(settings.BASE_DIR) / 'data' / 'knowledge'


class FaissRetriever:
    def __init__(self):
        self._model = None
        self._index = None
        self._metadata = []
        self._load_error = None
        self._use_mock = _env_bool('USE_MOCK_RAG', False)
        self._data_dir = _data_dir()
        self._index_path = self._data_dir / 'faiss.index'
        self._meta_path = self._data_dir / 'metadata.json'
        self._seed_path = self._data_dir / 'seed.json'

        if self._use_mock:
            return

        try:
            self._load()
        except Exception as exc:
            self._load_error = str(exc)

    @property
    def is_available(self) -> bool:
        if self._use_mock:
            return False
        return self._index is not None and bool(self._metadata)

    def _load(self):
        if not self._index_path.exists() or not self._meta_path.exists():
            if self._seed_path.exists():
                self._rebuild_index()
            else:
                raise RAGServiceUnavailable(
                    f'FAISS index not found under {self._data_dir}'
                )

        import faiss
        from sentence_transformers import SentenceTransformer

        model_name = os.getenv('SENTENCE_TRANSFORMER_MODEL', DEFAULT_MODEL)
        self._model = SentenceTransformer(model_name)
        self._index = faiss.read_index(str(self._index_path))
        with self._meta_path.open(encoding='utf-8') as f:
            self._metadata = json.load(f)

    def _rebuild_index(self):
        import faiss
        import numpy as np
        from sentence_transformers import SentenceTransformer

        model_name = os.getenv('SENTENCE_TRANSFORMER_MODEL', DEFAULT_MODEL)
        self._model = SentenceTransformer(model_name)

        records = []

        if self._seed_path.exists():
            with self._seed_path.open(encoding='utf-8') as f:
                records.extend(json.load(f))

        try:
            from apps.knowledge.models import KnowledgeChunk
            db_chunks = (
                KnowledgeChunk.objects
                .select_related('document')
                .filter(document__is_active=True)
                .values('text', 'document__doc_id', 'document__title', 'document__source_label')
            )
            for chunk in db_chunks:
                records.append({
                    'text': chunk['text'],
                    'source': chunk['document__source_label'] or chunk['document__title'],
                    'pest_type': '',
                    'doc_id': chunk['document__doc_id'],
                })
        except Exception:
            pass

        if not records:
            raise RAGServiceUnavailable(f'No data available to build FAISS index under {self._data_dir}')

        texts = [r['text'] for r in records]
        embeddings = self._model.encode(texts, normalize_embeddings=True)
        vectors = np.array(embeddings, dtype='float32')

        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        faiss.write_index(index, str(self._index_path))
        with self._meta_path.open('w', encoding='utf-8') as f:
            json.dump(records, f, ensure_ascii=False, indent=2)

        self._index = index
        self._metadata = records

    def retrieve(self, query: str, top_k: int = 3) -> list[dict]:
        if not self.is_available:
            raise RAGServiceUnavailable(
                self._load_error or 'FAISS retriever is unavailable'
            )

        import numpy as np

        vector = self._model.encode([query], normalize_embeddings=True)
        vectors = np.array(vector, dtype='float32')
        k = min(top_k, len(self._metadata))
        scores, indices = self._index.search(vectors, k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            item = dict(self._metadata[idx])
            item['score'] = float(score)
            results.append(item)
        return results


_retriever = None


def get_faiss_retriever() -> FaissRetriever:
    global _retriever
    if _retriever is None:
        _retriever = FaissRetriever()
    return _retriever


def reset_faiss_retriever():
    global _retriever
    _retriever = None
