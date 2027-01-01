"""Shared by the feature routes: error codes and one-JSON-object-per-line replies."""

import json
import logging
from typing import AsyncIterator

from fastapi.responses import StreamingResponse

from app.schemas import fail
from app.services import market, rag
from app.services.checklist import NoChecklist, NotACompany
from app.services.debate import SamePersona
from app.services.history import HistoryUnavailable
from app.services.personas import PersonaUnavailable

log = logging.getLogger(__name__)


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
    if isinstance(e, rag.LLMUnavailable):
        return 503, fail("LLM_NOT_CONFIGURED", str(e))
    if isinstance(e, rag.LLMFailed):
        return 502, fail("LLM_ERROR", f"The model call failed: {e}")
    log.exception("request failed", exc_info=e)
    return 500, fail("INTERNAL", "Something went wrong while answering.")


def ndjson(events: AsyncIterator[dict]) -> StreamingResponse:
    async def lines():
        try:
            async for event in events:
                yield json.dumps(event) + "\n"
        except Exception as e:      # headers are already sent, so report it in the stream
            yield json.dumps({"type": "error", "error": error(e)[1]["error"]}) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache"})
