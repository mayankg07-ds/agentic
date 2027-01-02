from fastapi import APIRouter

from app.routers.streaming import Session, reply
from app.services import history

router = APIRouter(prefix="/conversations", tags=["conversations"])

MISSING = "That chat no longer exists."


@router.get("")
async def listing(session: Session):
    return await reply(history.listing(session), MISSING)


@router.get("/{conversation_id}")
async def get(conversation_id: str, session: Session):
    return await reply(history.get(session, conversation_id), MISSING)


@router.delete("/{conversation_id}")
async def delete(conversation_id: str, session: Session):
    return await reply(history.delete(session, conversation_id), MISSING)
