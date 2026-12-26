from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.schemas import ChatRequest, fail, ok
from app.services import rag
from app.services.personas import PersonaUnavailable, resolve_persona

router = APIRouter(tags=["chat"])


@router.post("/chat")
async def chat(req: ChatRequest):
    try:
        persona = resolve_persona(req.persona)
    except PersonaUnavailable as e:
        return JSONResponse(status_code=400, content=fail("PERSONA_UNAVAILABLE", str(e)))
    try:
        data = await rag.answer(req.query, persona, owner=req.session_id)
    except rag.LLMUnavailable as e:
        return JSONResponse(status_code=503, content=fail("LLM_NOT_CONFIGURED", str(e)))
    except rag.LLMFailed as e:
        return JSONResponse(status_code=502, content=fail("LLM_ERROR", f"The model call failed: {e}"))
    return ok(data)
