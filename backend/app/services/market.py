"""Live market data: company fundamentals (Yahoo Finance) and macro indicators (FRED).

Everything is cached, because Yahoo rate-limits and figures barely move within minutes.
All functions block; call them with asyncio.to_thread from async code.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)

QUOTE_TTL, SYMBOL_TTL, MACRO_TTL = 5 * 60, 24 * 3600, 6 * 3600
TRADEABLE = ("EQUITY", "ETF")


class SymbolNotFound(LookupError):
    pass


class MarketUnavailable(RuntimeError):
    """The data provider failed or is unreachable."""


# --------------------------------------------------------------------------- cache
_cache: dict[tuple, tuple[float, Any]] = {}
_lock = threading.Lock()


def clear_cache() -> None:
    with _lock:
        _cache.clear()


def _cached(key: tuple, ttl: float, load: Callable[[], Any]) -> Any:
    """Failures raise and are not cached, so the next question tries again."""
    with _lock:
        hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < ttl:
        return hit[1]
    value = load()
    with _lock:
        _cache[key] = (time.monotonic(), value)
    return value


# --------------------------------------------------------------------------- companies
def _yahoo_info(symbol: str) -> dict:
    import yfinance as yf

    try:
        return yf.Ticker(symbol).info or {}
    except Exception as e:
        raise MarketUnavailable(f"Yahoo Finance did not respond for {symbol}.") from e


def _yahoo_search(name: str) -> list[dict]:
    import yfinance as yf

    try:
        return yf.Search(name, max_results=6, news_count=0).quotes
    except Exception as e:
        raise MarketUnavailable("Yahoo Finance search did not respond.") from e


def resolve_symbol(name: str) -> str:
    """Company name or ticker -> ticker. Yahoo lists the main listing first."""
    # Share classes: Yahoo says BRK-B, and BRK.B finds unrelated companies.
    name = re.sub(r"^([A-Za-z]{1,5})[./]([ABCabc])$", r"\1-\2", name.strip())

    def load() -> str:
        found = [q["symbol"] for q in _yahoo_search(name) if q.get("quoteType") in TRADEABLE]
        if not found:
            raise SymbolNotFound(f"No listed company found for '{name}'.")
        exact = [s for s in found if s.upper() == name.upper()]
        return (exact or found)[0]

    return _cached(("symbol", name.lower()), SYMBOL_TTL, load)


def _pct(x: Optional[float]) -> Optional[float]:
    return None if x is None else round(x * 100, 1)


def _num(x: Any) -> Optional[float]:
    return round(float(x), 2) if isinstance(x, (int, float)) else None


def get_quote(symbol: str) -> dict:
    """Price and fundamentals. Missing figures are None, never guessed."""
    symbol = symbol.strip().upper()

    def load() -> dict:
        i = _yahoo_info(symbol)
        price = i.get("currentPrice") or i.get("regularMarketPrice")
        if not price:
            raise SymbolNotFound(f"No price found for '{symbol}'.")
        pe = _num(i.get("trailingPE"))
        stamp = i.get("regularMarketTime")
        when = datetime.fromtimestamp(stamp, timezone.utc) if stamp else datetime.now(timezone.utc)
        return {
            "symbol": symbol,
            "name": i.get("longName") or i.get("shortName") or symbol,
            "currency": i.get("currency") or "",
            "price": _num(price),
            "pe": pe,
            "forward_pe": _num(i.get("forwardPE")),
            "earnings_yield_pct": round(100 / pe, 1) if pe and pe > 0 else None,
            "peg": _num(i.get("trailingPegRatio") or i.get("pegRatio")),
            "price_to_book": _num(i.get("priceToBook")),
            "market_cap": i.get("marketCap"),
            "return_on_equity_pct": _pct(i.get("returnOnEquity")),
            "profit_margin_pct": _pct(i.get("profitMargins")),
            "earnings_growth_pct": _pct(i.get("earningsGrowth")),
            "revenue_growth_pct": _pct(i.get("revenueGrowth")),
            "debt_to_equity_pct": _num(i.get("debtToEquity")),       # Yahoo reports a percentage
            "free_cash_flow": i.get("freeCashflow"),
            "dividend_yield_pct": _num(i.get("dividendYield")),      # already a percentage
            "week52_low": _num(i.get("fiftyTwoWeekLow")),
            "week52_high": _num(i.get("fiftyTwoWeekHigh")),
            "financial_currency": i.get("financialCurrency") or i.get("currency") or "",
            "as_of": when.strftime("%Y-%m-%d %H:%M UTC"),
            "source": "Yahoo Finance",
            "type": i.get("quoteType"),
            "sector": i.get("sector"),
            "total_cash": i.get("totalCash"),
            "total_debt": i.get("totalDebt"),
        }

    return _cached(("quote", symbol), QUOTE_TTL, load)


_YEARLY = {"net_income": "Net Income", "equity": "Stockholders Equity", "total_debt": "Total Debt",
           "long_term_debt": "Long Term Debt", "free_cash_flow": "Free Cash Flow", "shares": "Ordinary Shares Number",
           "current_assets": "Current Assets", "current_liabilities": "Current Liabilities"}


def _yahoo_years(symbol: str) -> dict[str, dict[str, float]]:
    """{year end: {Yahoo's row name: value}} from the three yearly statements."""
    import yfinance as yf

    out: dict[str, dict[str, float]] = {}
    try:
        t = yf.Ticker(symbol)
        for frame in (t.income_stmt, t.balance_sheet, t.cashflow):
            for day in frame.columns:
                for row in frame.index.intersection(list(_YEARLY.values())):
                    v = frame.at[row, day]
                    if v == v:                  # not NaN
                        out.setdefault(str(day)[:10], {})[row] = float(v)
    except Exception as e:
        raise MarketUnavailable(f"Yahoo Finance did not return accounts for {symbol}.") from e
    return out


# Some exchanges quote prices in hundredths of the currency.
_HUNDREDTHS = {"GBp": "GBP", "GBX": "GBP", "ZAc": "ZAR", "ILA": "ILS"}


def get_usd_rate(currency: str) -> float:
    """What one unit of a currency is worth in US dollars."""
    if currency in _HUNDREDTHS:
        return get_usd_rate(_HUNDREDTHS[currency]) / 100
    if currency == "USD":
        return 1.0

    def load() -> float:
        per_dollar = _yahoo_info(f"USD{currency}=X").get("regularMarketPrice")
        if not per_dollar:
            raise MarketUnavailable(f"There is no exchange rate for '{currency}'.")
        return 1 / per_dollar

    return _cached(("usd", currency), QUOTE_TTL, load)


def get_years(symbol: str) -> list[dict]:
    """Yearly accounts, oldest first (Yahoo has about four years). Missing figures are None."""
    symbol = symbol.strip().upper()

    def load() -> list[dict]:
        found = _yahoo_years(symbol)
        years = [{"year_end": day, **{k: rows.get(name) for k, name in _YEARLY.items()}}
                 for day, rows in sorted(found.items()) if "Net Income" in rows]
        if not years:           # also what a rate limit looks like, so it must not be cached
            raise MarketUnavailable(f"Yahoo Finance has no yearly accounts for {symbol}.")
        return years

    return _cached(("years", symbol), SYMBOL_TTL, load)


def _yahoo_dividend_years(symbol: str) -> set[int]:
    import yfinance as yf

    try:
        return {day.year for day in yf.Ticker(symbol).dividends.index}
    except Exception as e:
        raise MarketUnavailable(f"Yahoo Finance did not return dividends for {symbol}.") from e


def get_dividend_streak(symbol: str) -> int:
    """Calendar years in a row with a dividend, up to this year or, early in the year, last year."""
    symbol = symbol.strip().upper()

    def load() -> int:
        paid, year = _yahoo_dividend_years(symbol), datetime.now(timezone.utc).year
        year -= year not in paid
        n = 0
        while year - n in paid:
            n += 1
        return n

    return _cached(("dividends", symbol), SYMBOL_TTL, load)


# --------------------------------------------------------------------------- macro
# FRED series -> (id, label, units). units=pc1 asks for % change from a year ago.
FRED_SERIES = {
    "FEDFUNDS": ("fed_funds_rate_pct", "US Fed funds rate (monthly average)", "lin"),
    "DGS10": ("treasury_10y_pct", "US 10-year Treasury yield", "lin"),
    "CPIAUCSL": ("inflation_pct", "US inflation (CPI, year on year)", "pc1"),
    "UNRATE": ("unemployment_pct", "US unemployment rate", "lin"),
}


def _fred(series: str, units: str, key: str) -> dict:
    try:
        r = httpx.get(
            "https://api.stlouisfed.org/fred/series/observations",
            params={"series_id": series, "units": units, "api_key": key, "file_type": "json",
                    "sort_order": "desc", "limit": 10},
            timeout=10,
        )
        r.raise_for_status()
        rows = [o for o in r.json()["observations"] if o["value"] != "."]
        return {"value": round(float(rows[0]["value"]), 2), "date": rows[0]["date"]}
    except Exception as e:
        # `from None`: httpx errors contain the URL, and the URL contains the API key.
        raise MarketUnavailable(f"FRED request failed ({type(e).__name__}).") from None


def get_macro() -> dict:
    """{indicators: {id: {label, value, date}}, source}. Without a FRED key only the
    10-year Treasury yield is available, from Yahoo."""
    key = get_settings().fred_api_key

    def load() -> dict:
        if not key:
            i = _yahoo_info("^TNX")
            if not i.get("regularMarketPrice"):
                raise MarketUnavailable("Yahoo Finance has no Treasury yield right now.")
            stamp = i.get("regularMarketTime")
            when = datetime.fromtimestamp(stamp, timezone.utc) if stamp else datetime.now(timezone.utc)
            return {"source": "Yahoo Finance", "indicators": {"treasury_10y_pct": {
                "label": FRED_SERIES["DGS10"][1], "value": _num(i["regularMarketPrice"]),
                "date": when.strftime("%Y-%m-%d")}}}
        out, error = {}, None
        for series, (id_, label, units) in FRED_SERIES.items():
            try:
                out[id_] = {"label": label, **_fred(series, units, key)}
            except MarketUnavailable as e:
                error = e
                log.warning("macro %s: %s", series, e)
        if not out:
            raise error
        return {"source": "FRED, Federal Reserve Bank of St. Louis", "indicators": out}

    return _cached(("macro", bool(key)), MACRO_TTL, load)


# --------------------------------------------------------------------------- as a citable source
def _big(x: Optional[float], cur: str) -> Optional[str]:
    if x is None:
        return None
    for size, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million")):
        if abs(x) >= size:
            return f"{cur} {x / size:.2f} {word}"
    return f"{cur} {x:,.0f}"


def _source(id_: str, title: str, author: str, lines: list[str]) -> dict:
    """Shaped like a retrieved passage, so citing and checking work the same way."""
    return {"chunk_id": f"market-{id_}", "book": title, "author": author, "page": None,
            "persona_tag": "market", "type": "market", "scope": "global",
            "passage": "\n".join(lines), "score": 1.0}


def quote_source(q: dict) -> dict:
    cur, fin = q["currency"], q["financial_currency"]
    rows = [
        ("Share price", f"{cur} {q['price']:,}"),
        ("52-week range", f"{cur} {q['week52_low']:,} to {q['week52_high']:,}"
         if q["week52_low"] and q["week52_high"] else None),
        ("Market value", _big(q["market_cap"], cur)),
        ("P/E, last 12 months", q["pe"]),
        ("P/E, forward estimate", q["forward_pe"]),
        ("Earnings yield (inverse of P/E)", q["earnings_yield_pct"] and f"{q['earnings_yield_pct']}%"),
        ("PEG ratio", q["peg"]),
        ("Price to book", q["price_to_book"]),
        ("Return on equity", q["return_on_equity_pct"] and f"{q['return_on_equity_pct']}%"),
        ("Net profit margin", q["profit_margin_pct"] and f"{q['profit_margin_pct']}%"),
        ("Earnings growth, latest quarter vs a year ago",
         q["earnings_growth_pct"] and f"{q['earnings_growth_pct']}%"),
        ("Revenue growth, latest quarter vs a year ago",
         q["revenue_growth_pct"] and f"{q['revenue_growth_pct']}%"),
        ("Debt as % of equity", q["debt_to_equity_pct"] and f"{q['debt_to_equity_pct']}%"),
        ("Free cash flow, last 12 months", _big(q["free_cash_flow"], fin)),
        ("Dividend yield", q["dividend_yield_pct"] and f"{q['dividend_yield_pct']}%"),
    ]
    known = [f"{k}: {v}" for k, v in rows if v is not None]
    missing = [k for k, v in rows if v is None]
    lines = [f"{q['name']} ({q['symbol']}), as of {q['as_of']}", *known]
    if missing:
        lines.append("Not available: " + ", ".join(missing))
    return _source(q["symbol"], f"Live data: {q['name']} ({q['symbol']})", q["source"], lines)


def macro_source(m: dict) -> dict:
    lines = [f"{i['label']}: {i['value']}% ({i['date']})" for i in m["indicators"].values()]
    return _source("macro", "Live data: US economy", m["source"], lines)
