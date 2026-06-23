# Knowledge Assets

This public repository keeps only the lightweight files needed to explain the knowledge workflow.

Included:

- `seed.json`: small seed data for treatment records
- `build_index.py`: helper for rebuilding a FAISS index from local assets

Not included in the public repository:

- raw source PDFs
- generated `faiss.index`
- generated `metadata.json`

If you want full local RAG retrieval:

1. add your own source files under `backend/data/knowledge/docs/`
2. prepare or import treatment data
3. rebuild the index locally
4. set `USE_MOCK_RAG=false` in `backend/.env`
