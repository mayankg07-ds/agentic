import asyncio

from fastapi import APIRouter, Request
from starlette.datastructures import UploadFile

from app.core.config import get_settings
from app.routers.streaming import Session, reply
from app.services import retrieval, uploads
from app.services.ingestion import NotAPDFError, TooLargeError

router = APIRouter(prefix="/documents", tags=["documents"])

MISSING = "That document no longer exists."
FORM_OVERHEAD = 10_000      # the multipart wrapping around the file


@router.get("")
async def listing(session: Session):
    return await reply(asyncio.to_thread(retrieval.documents, session), MISSING)


@router.post("")
async def add(request: Request, session: Session):
    """Multipart form with one PDF in `file`. Takes about a minute for a long report."""
    async def work() -> dict:
        limit = get_settings().upload_max_mb
        size = request.headers.get("content-length", "")
        # Checked before reading, so an oversized file is refused without being received.
        if not size.isdigit() or int(size) > limit * 1024 * 1024 + FORM_OVERHEAD:
            raise TooLargeError(f"The file must be at most {limit} MB.")
        async with request.form(max_files=1) as form:
            file = form.get("file")
            if not isinstance(file, UploadFile):
                raise NotAPDFError("Choose a PDF file.")
            raw, name = await file.read(), file.filename or ""
        return await asyncio.to_thread(uploads.add, session, name, raw)
    return await reply(work(), MISSING)


@router.delete("/{doc_id}")
async def delete(doc_id: str, session: Session):
    return await reply(asyncio.to_thread(uploads.remove, session, doc_id), MISSING)
