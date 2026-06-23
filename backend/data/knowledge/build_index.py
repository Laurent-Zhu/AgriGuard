#!/usr/bin/env python
"""Build FAISS index from seed.json. Run from repo root:

    python backend/data/knowledge/build_index.py
"""
import json
import sys
from pathlib import Path

import faiss
import numpy as np

DATA_DIR = Path(__file__).resolve().parent
SEED_PATH = DATA_DIR / 'seed.json'
INDEX_PATH = DATA_DIR / 'faiss.index'
META_PATH = DATA_DIR / 'metadata.json'
DEFAULT_MODEL = 'paraphrase-multilingual-MiniLM-L12-v2'


def main():
    if not SEED_PATH.exists():
        print(f'Seed file not found: {SEED_PATH}', file=sys.stderr)
        sys.exit(1)

    from sentence_transformers import SentenceTransformer

    model_name = __import__('os').environ.get('SENTENCE_TRANSFORMER_MODEL', DEFAULT_MODEL)
    model = SentenceTransformer(model_name)

    with SEED_PATH.open(encoding='utf-8') as f:
        records = json.load(f)

    texts = [r['text'] for r in records]
    embeddings = model.encode(texts, normalize_embeddings=True)
    vectors = np.array(embeddings, dtype='float32')

    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)

    faiss.write_index(index, str(INDEX_PATH))
    with META_PATH.open('w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    print(f'Built index with {len(records)} records -> {INDEX_PATH}')


if __name__ == '__main__':
    main()
