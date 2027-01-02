"""A user's own PDFs: add, list, remove. Searching them is in retrieval.search_uploads.

They live in their own collection, apart from the books, and every read and delete filters on
the owner. The file itself is not kept, only its text, split into passages.
"""

from __future__ import annotations

import re
import tempfile
import threading
from pathlib import Path

from app.services import retrieval
from app.services.ingestion import IngestError, delete_document, ingest_pdf, upload_id

MAX_DOCUMENTS = 5
TITLE_CHARS = 80

_one_at_a_time = threading.Lock()      # reading a PDF keeps the processor busy; two at once help nobody


class TooManyDocuments(IngestError):
    pass


def title_from(filename: str) -> str:
    """A readable title. It reaches prompts and the page, so odd characters go."""
    name = re.split(r"[\\/]", filename)[-1]
    name = re.sub(r"\.pdf$", "", name, flags=re.IGNORECASE)
    name = " ".join(re.sub(r"[^\w\s.,&()'-]|_", " ", name).split())
    return name[:TITLE_CHARS].strip() or "Uploaded document"


def add(owner: str, filename: str, raw: bytes) -> dict:
    """Reads and indexes a PDF. The same file again replaces itself. Raises IngestError."""
    with _one_at_a_time, tempfile.TemporaryDirectory() as folder:
        others = {d["doc_id"] for d in retrieval.documents(owner)} - {upload_id(owner, raw)}
        if len(others) >= MAX_DOCUMENTS:
            raise TooManyDocuments(f"You can keep {MAX_DOCUMENTS} documents. Remove one first.")
        path = Path(folder) / "upload.pdf"
        path.write_bytes(raw)
        r = ingest_pdf(path, scope="user", owner=owner, title=title_from(filename))
    return {"doc_id": r.doc_id, "title": r.book, "pages": r.pages, "warnings": r.warnings}


def remove(owner: str, doc_id: str) -> bool:
    if doc_id not in {d["doc_id"] for d in retrieval.documents(owner)}:
        return False
    delete_document(doc_id, owner=owner)
    return True
