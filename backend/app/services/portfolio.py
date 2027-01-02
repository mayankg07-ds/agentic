"""Portfolio check: every holding against every investor's buy checklist. No language model.

Nothing is stored: the browser keeps the list of holdings and sends it with each check.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from app.services import checklist, market
from app.services.personas import PersonaUnavailable, get_persona

PARALLEL = 4        # companies at a time; more makes Yahoo Finance refuse requests


def _look_up(h: dict) -> dict:
    """{company, shares, q, years}, or {company, error} if there is no such company or price."""
    try:
        q, years = checklist.figures(h["company"], dividends=True)
        return {**h, "q": q, "years": years}
    except (market.SymbolNotFound, market.MarketUnavailable) as e:
        return {**h, "error": str(e)}


def _merge(found: list[dict]) -> list[dict]:
    """"ITC" and "ITC.NS" are one holding. Its shares are unknown if either count is."""
    out: dict[str, dict] = {}
    for h in found:
        same = out.get(h["q"]["symbol"])
        if same:
            same["shares"] = same["shares"] + h["shares"] if same["shares"] and h["shares"] else None
        else:
            out[h["q"]["symbol"]] = dict(h)
    return list(out.values())


def _weights(holdings: list[dict]) -> tuple[list[Optional[float]], Optional[str]]:
    """(each holding's share of the total in %, or None for all; why not)"""
    if not holdings or not all(h["shares"] for h in holdings):
        return [None] * len(holdings), "Enter the number of shares for every holding to see how much each one makes up."
    try:
        worth = [h["shares"] * h["q"]["price"] * market.get_usd_rate(h["q"]["currency"]) for h in holdings]
    except (market.SymbolNotFound, market.MarketUnavailable):
        return [None] * len(holdings), "The exchange rates needed to compare these holdings are not available right now."
    return [round(w / sum(worth) * 100, 1) for w in worth], None


def _check(persona_id: str, h: dict) -> dict:
    r = checklist.assess(persona_id, h["q"], h["years"])
    return {"met": r["met"], "measured": r["measured"],
            "criteria": [{k: c[k] for k in ("id", "title", "status", "finding")} for c in r["criteria"]]}


def check(holdings: list[dict]) -> dict:
    """holdings: [{company, shares or None}]. Blocks; call with asyncio.to_thread."""
    investors = []
    for pid in checklist.CRITERIA:
        try:
            investors.append(get_persona(pid))
        except PersonaUnavailable:
            continue
    with ThreadPoolExecutor(PARALLEL) as pool:
        found = list(pool.map(_look_up, holdings))
    known = _merge([h for h in found if "q" in h])
    weights, why_no_weights = _weights(known)

    rows = []
    for h, weight in zip(known, weights):
        q = h["q"]
        fund = checklist.is_fund(q)
        rows.append({
            "symbol": q["symbol"], "name": q["name"], "currency": q["currency"], "price": q["price"],
            "shares": h["shares"], "value": round(h["shares"] * q["price"], 2) if h["shares"] else None,
            "weight_pct": weight, "as_of": q["as_of"],
            "not_checked": "This is a fund, and the checklists only work for companies." if fund else None,
            "checks": {} if fund else {p.id: _check(p.id, h) for p in investors},
        })
    checked = [r["checks"] for r in rows if r["checks"]]
    return {
        "holdings": rows,
        "investors": [{"id": p.id, "name": p.name,
                       "met": sum(c[p.id]["met"] for c in checked),
                       "measured": sum(c[p.id]["measured"] for c in checked)} for p in investors],
        "failed": [{"company": h["company"], "message": h["error"]} for h in found if "error" in h],
        "why_no_weights": why_no_weights,
        "note": checklist.NOTE,
    }
