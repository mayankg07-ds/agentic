from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.routers.streaming import error, ndjson
from app.schemas import ChatRequest, ok
from app.services import agent

router = APIRouter(tags=["chat"])


@router.post("/chat")
async def chat(req: ChatRequest):
    try:
        return ok(await agent.run(req.query, req.persona, req.session_id))
    except Exception as e:
        status, body = error(e)
        return JSONResponse(status_code=status, content=body)


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    """One JSON object per line: any number of {"type": "step"}, then one
    {"type": "result", "data"} or {"type": "error", "error"}."""
    return ndjson(agent.stream(req.query, req.persona, req.session_id))
