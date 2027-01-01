from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.routers.streaming import error, ndjson
from app.schemas import DebateRequest, ok
from app.services import debate

router = APIRouter(tags=["debate"])


@router.post("/debate")
async def run(req: DebateRequest):
    try:
        return ok(await debate.run(req.topic, req.persona_a, req.persona_b))
    except Exception as e:
        status, body = error(e)
        return JSONResponse(status_code=status, content=body)


@router.post("/debate/stream")
async def stream(req: DebateRequest):
    """Like /chat/stream, plus {"type": "turn", "data"} as soon as each side has spoken."""
    return ndjson(debate.stream(req.topic, req.persona_a, req.persona_b))
