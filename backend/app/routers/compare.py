from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.routers.streaming import error, ndjson
from app.schemas import CompareRequest, ok
from app.services import compare

router = APIRouter(tags=["compare"])


@router.post("/compare")
async def run(req: CompareRequest):
    try:
        return ok(await compare.run(req.question, req.personas))
    except Exception as e:
        status, body = error(e)
        return JSONResponse(status_code=status, content=body)


@router.post("/compare/stream")
async def stream(req: CompareRequest):
    """Like /chat/stream, plus {"type": "answer", "data"} as soon as each investor's answer is ready."""
    return ndjson(compare.stream(req.question, req.personas))
