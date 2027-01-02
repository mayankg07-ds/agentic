"""Shared by the feature routes: error codes, the session header, and one-JSON-object-per-line replies."""

import json
import logging
from typing import Annotated, AsyncIterator, Awaitable

from fastapi import Header
from fastapi.responses import JSONResponse, StreamingResponse

from app.schemas import fail, ok
from app.services import market, rag
from app.services.checklist import NoChecklist, NotACompany
from app.services.debate import SamePersona
from app.services.history import HistoryUnavailable
from app.services.ingestion import IngestError, NoTextError, NotAPDFError, TooLargeError
from app.services.personas import PersonaUnavailable
from app.services.uploads import TooManyDocuments

log = logging.getLogger(__name__)

# The browser's anonymous id. A header, because URLs end up in logs.
Session = Annotated[str, Header(alias="X-Session-Id", min_length=8, max_length=128)]


def error(e: Exception) -> tuple[int, dict]:
    if isinstance(e, PersonaUnavailable):
        return 400, fail("PERSONA_UNAVAILABLE", str(e))
    if isinstance(e, SamePersona):
        return 400, fail("SAME_PERSONA", str(e))
    if isinstance(e, NoChecklist):
        return 400, fail("NO_CHECKLIST", str(e))
    if isinstance(e, NotACompany):
        return 400, fail("NOT_A_COMPANY", str(e))
    if isinstance(e, market.SymbolNotFound):
        return 404, fail("SYMBOL_NOT_FOUND", str(e))
    if isinstance(e, market.MarketUnavailable):
        return 502, fail("MARKET_UNAVAILABLE", str(e))
    if isinstance(e, HistoryUnavailable):
        return 503, fail("HISTORY_UNAVAILABLE", str(e))
    for kind, status, code in ((NotAPDFError, 400, "NOT_A_PDF"), (TooLargeError, 413, "TOO_LARGE"),
                               (NoTextError, 422, "NO_TEXT"), (TooManyDocuments, 409, "TOO_MANY_DOCUMENTS"),
                               (IngestError, 400, "UNREADABLE_PDF")):
        if isinstance(e, kind):
            return status, fail(code, str(e))
    if isinstance(e, rag.LLMUnavailable):
        return 503, fail("LLM_NOT_CONFIGURED", str(e))
    if isinstance(e, rag.LLMFailed):
        return 502, fail("LLM_ERROR", f"The model call failed: {e}")
    log.exception("request failed", exc_info=e)
    return 500, fail("INTERNAL", "Something went wrong while answering.")


async def reply(work: Awaitable, missing: str) -> dict | JSONResponse:
    """The result in the usual envelope; None or False means there is no such thing."""
    try:
        found = await work
    except Exception as e:
        status, body = error(e)
        return JSONResponse(status_code=status, content=body)
    if found is None or found is False:
        return JSONResponse(status_code=404, content=fail("NOT_FOUND", missing))
    return ok(found)


def ndjson(events: AsyncIterator[dict]) -> StreamingResponse:
    async def lines():
        try:
            async for event in events:
                yield json.dumps(event) + "\n"
        except Exception as e:      # headers are already sent, so report it in the stream
            yield json.dumps({"type": "error", "error": error(e)[1]["error"]}) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache"})
