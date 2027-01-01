from typing import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.routers.streaming import error, ndjson
from app.schemas import ChatRequest, ok
from app.services import agent, history

router = APIRouter(tags=["chat"])


async def _answer(req: ChatRequest) -> AsyncIterator[dict]:
    """The agent's events, with earlier turns as context and the result saved to the conversation."""
    past = await history.recall(req.session_id, req.conversation_id)
    async for event in agent.stream(req.query, req.persona, req.session_id, past):
        if event["type"] == "result":
            event["data"]["conversation_id"] = await history.save(
                req.session_id, req.conversation_id, req.query, event["data"])
        yield event


@router.post("/chat")
async def chat(req: ChatRequest):
    try:
        async for event in _answer(req):
            if event["type"] == "result":
                return ok(event["data"])
        raise RuntimeError("the agent finished without a result")
    except Exception as e:
        status, body = error(e)
        return JSONResponse(status_code=status, content=body)


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    """One JSON object per line: any number of {"type": "step"}, then one
    {"type": "result", "data"} or {"type": "error", "error"}."""
    return ndjson(_answer(req))
