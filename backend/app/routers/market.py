import asyncio

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.schemas import fail, ok
from app.services import market

router = APIRouter(prefix="/market", tags=["market"])


async def _run(fn, *args):
    try:
        return ok(await asyncio.to_thread(fn, *args))
    except market.SymbolNotFound as e:
        return JSONResponse(status_code=404, content=fail("SYMBOL_NOT_FOUND", str(e)))
    except market.MarketUnavailable as e:
        return JSONResponse(status_code=502, content=fail("MARKET_UNAVAILABLE", str(e)))


@router.get("/quote/{symbol}")
async def quote(symbol: str):
    return await _run(market.get_quote, symbol)


@router.get("/macro")
async def macro():
    return await _run(market.get_macro)
