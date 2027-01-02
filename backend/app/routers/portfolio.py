import asyncio

from fastapi import APIRouter

from app.routers.streaming import reply
from app.schemas import PortfolioRequest
from app.services import portfolio

router = APIRouter(tags=["portfolio"])


@router.post("/portfolio")
async def check(req: PortfolioRequest):
    """Every holding against every checklist. Nothing is stored."""
    return await reply(asyncio.to_thread(portfolio.check, [h.model_dump() for h in req.holdings]), "No holdings.")
