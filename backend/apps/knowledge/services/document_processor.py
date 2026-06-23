from __future__ import annotations

from typing import Iterator

CHUNK_SIZE = 400
CHUNK_OVERLAP = 50


def _chunk_text(text: str) -> Iterator[tuple[str, int]]:
    step = CHUNK_SIZE - CHUNK_OVERLAP
    text = text.strip()
    idx = 0
    chunk_index = 0
    while idx < len(text):
        yield text[idx:idx + CHUNK_SIZE], chunk_index
        idx += step
        chunk_index += 1


def extract_and_chunk(file_obj, filename: str) -> list[dict]:
    """Extract text from a file-like object (PDF/TXT/MD) and return chunks.

    Each chunk: {text, page_num, chunk_index}.
    """
    suffix = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''

    if suffix == 'pdf':
        return _process_pdf(file_obj)
    return _process_plaintext(file_obj, filename)


def _process_pdf(file_obj) -> list[dict]:
    from pypdf import PdfReader

    reader = PdfReader(file_obj)
    chunks = []
    for page_num, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or '').strip()
        if not text:
            continue
        for chunk_text, chunk_index in _chunk_text(text):
            if chunk_text.strip():
                chunks.append({'text': chunk_text, 'page_num': page_num, 'chunk_index': chunk_index})
    return chunks


def _process_plaintext(file_obj, filename: str) -> list[dict]:
    raw = file_obj.read()
    if isinstance(raw, bytes):
        raw = raw.decode('utf-8', errors='replace')
    chunks = []
    for chunk_text, chunk_index in _chunk_text(raw):
        if chunk_text.strip():
            chunks.append({'text': chunk_text, 'page_num': 0, 'chunk_index': chunk_index})
    return chunks
