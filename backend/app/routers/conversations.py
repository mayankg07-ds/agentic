from typing import Annotated

from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse

from app.routers.streaming import error
from app.schemas import fail, ok
from app.services import history

router = APIRouter(prefix="/conversations", tags=["conversations"])

# The browser's anonymous id. A header, because URLs end up in logs.
Session = Annotated[str, Header(alias="X-Session-Id", min_length=8, max_length=128)]


async def _reply(work) -> dict | JSONResponse:
    try:
        found = await work
    except Exception as e:
        status, body = error(e)
        return JSONResponse(status_code=status, content=body)
    if found is None or found is False:
        return JSONResponse(status_code=404, content=fail("NOT_FOUND", "That chat no longer exists."))
    return ok(found)


@router.get("")
async def listing(session: Session):
    return await _reply(history.listing(session))


@router.get("/{conversation_id}")
async def get(conversation_id: str, session: Session):
    return await _reply(history.get(session, conversation_id))


@router.delete("/{conversation_id}")
async def delete(conversation_id: str, session: Session):
    return await _reply(history.delete(session, conversation_id))
