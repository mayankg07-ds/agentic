import json
import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse, StreamingResponse

from app.schemas import ChatRequest, fail, ok
from app.services import agent, rag
from app.services.personas import PersonaUnavailable

log = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])


def _error(e: Exception) -> tuple[int, dict]:
    if isinstance(e, PersonaUnavailable):
        return 400, fail("PERSONA_UNAVAILABLE", str(e))
    if isinstance(e, rag.LLMUnavailable):
        return 503, fail("LLM_NOT_CONFIGURED", str(e))
    if isinstance(e, rag.LLMFailed):
        return 502, fail("LLM_ERROR", f"The model call failed: {e}")
    log.exception("chat failed", exc_info=e)
    return 500, fail("INTERNAL", "Something went wrong while answering.")


@router.post("/chat")
async def chat(req: ChatRequest):
    try:
        return ok(await agent.run(req.query, req.persona, req.session_id))
    except Exception as e:
        status, body = _error(e)
        return JSONResponse(status_code=status, content=body)


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    """One JSON object per line: any number of {"type": "step"}, then one
    {"type": "result", "data"} or {"type": "error", "error"}."""

    async def lines():
        try:
            async for event in agent.stream(req.query, req.persona, req.session_id):
                yield json.dumps(event) + "\n"
        except Exception as e:      # headers are already sent, so report it in the stream
            yield json.dumps({"type": "error", "error": _error(e)[1]["error"]}) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache"})
