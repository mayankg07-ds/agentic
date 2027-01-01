import asyncio

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.routers.streaming import error
from app.schemas import ChecklistRequest, ok
from app.services import checklist

router = APIRouter(tags=["checklist"])


@router.post("/checklist")
async def build(req: ChecklistRequest):
    try:
        return ok(await asyncio.to_thread(checklist.build, req.company, req.persona))
    except Exception as e:
        status, body = error(e)
        return JSONResponse(status_code=status, content=body)
