"""Buy checklist: an investor's stated criteria against a company's real figures.

No language model is involved. Each criterion is a quote from the investor's own text plus an
arithmetic rule, so the same company always gets the same result. `cutoff` says where the
numbers in the rule come from: "book" (the text gives them) or "ours" (the text only uses words
like "little or no debt", so we had to choose).

Quotes are looked up in the index when used. One that can't be found is left out, never shown
without its source.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable, Optional

from app.services import market
from app.services.personas import get_persona
from app.services.retrieval import find_quote

log = logging.getLogger(__name__)

PASS, MIXED, FAIL, UNKNOWN = "pass", "mixed", "fail", "unknown"
Result = tuple[str, str]                 # (status, what the figures show)


class NoChecklist(ValueError):
    pass


class NotACompany(ValueError):
    pass


@dataclass(frozen=True)
class Quote:
    doc: str
    page: int
    text: str


@dataclass(frozen=True)
class Criterion:
    id: str
    title: str
    quote: Quote
    rule: str
    cutoff: str                                        # "book" | "ours"
    check: Callable[[dict, list[dict]], Result]        # (live quote, yearly accounts oldest first)
    financials: bool = True                            # False: means nothing for a bank or insurer


# --------------------------------------------------------------------------- figures
def _have(years: list[dict], *keys: str) -> list[dict]:
    return [y for y in years if all(y.get(k) is not None for k in keys)]


def _span(years: list[dict]) -> str:
    return f"{years[0]['year_end'][:4]}–{years[-1]['year_end'][:4]}"


def _list(values: list[float]) -> str:
    return ", ".join(f"{round(v)}%" for v in values)      # round() has no "-0"


def _num(value: float, *limits: float, digits: int = 1) -> str:
    """Rounded, but never so that it looks equal to a limit it only comes close to: 15.04 isn't "15.0"."""
    while digits < 4 and any(value != x and round(value, digits) == round(x, digits) for x in limits):
        digits += 1
    return f"{value:.{digits}f}"


NO_DATA = (UNKNOWN, "Yahoo Finance doesn't have the figures for this.")


def growth(years: list[dict]) -> tuple[Optional[float], str]:
    """(yearly growth in profit per share in %, explanation). None when it can't be worked out."""
    ys = _have(years, "net_income", "shares")
    if len(ys) < 3:
        return None, NO_DATA[1]
    first, last = (y["net_income"] / y["shares"] for y in (ys[0], ys[-1]))
    if last <= 0:
        return None, f"It made a loss in {ys[-1]['year_end'][:4]}."
    if first <= 0:
        return None, f"It made a loss in {ys[0]['year_end'][:4]}, so a growth rate would mean nothing."
    rate = ((last / first) ** (1 / (len(ys) - 1)) - 1) * 100
    return rate, f"Profit per share grew {rate:.1f}% a year over {_span(ys)}"


# --------------------------------------------------------------------------- Buffett
def consistent_earnings(q: dict, years: list[dict]) -> Result:
    ys = _have(years, "net_income")
    if len(ys) < 3:
        return NO_DATA
    losses = [y["year_end"][:4] for y in ys if y["net_income"] <= 0]
    if losses:
        return FAIL, f"It made a loss in {', '.join(losses)}."
    drop, year = min((b["net_income"] / a["net_income"] - 1, b["year_end"][:4]) for a, b in zip(ys, ys[1:]))
    if drop < -0.2:
        return MIXED, f"Profitable every year over {_span(ys)}, but profit fell {-drop:.0%} in {year}."
    return PASS, f"Profitable every year over {_span(ys)}, with no yearly fall above 20%."


def return_on_equity(q: dict, years: list[dict]) -> Result:
    ys = _have(years, "net_income", "equity")
    if len(ys) < 3:
        return NO_DATA
    if any(y["equity"] <= 0 for y in ys):
        return UNKNOWN, "It owed more than it owned in some years, so a return on equity means nothing."
    r = [y["net_income"] / y["equity"] * 100 for y in ys]
    avg = sum(r) / len(r)
    text = f"Return on equity averaged {avg:.0f}% over {_span(ys)} (yearly: {_list(r)})."
    return (PASS if avg > 20 and min(r) >= 15 else FAIL if avg < 15 else MIXED), text


def little_debt(q: dict, years: list[dict]) -> Result:
    ys = _have(years, "equity")
    if ys and ys[-1]["equity"] <= 0:
        return FAIL, "It owes more than everything it owns."
    d = q["debt_to_equity_pct"]
    if d is None:
        return NO_DATA
    return (PASS if d <= 50 else FAIL if d > 100 else MIXED), f"Debt is {_num(d, 50, 100, digits=0)}% of equity in its latest quarterly figures."


# --------------------------------------------------------------------------- Lynch
def _pe_and_growth(q: dict, years: list[dict]) -> tuple[Optional[Result], float, float, str]:
    """(a result if the test can't be done normally, P/E, growth, explanation)"""
    rate, text = growth(years)
    pe = q["pe"]
    if rate is None:
        lost = text.startswith("It made a loss") and "mean nothing" not in text
        return (FAIL if lost else UNKNOWN, text), 0, 0, text
    if pe is None or pe <= 0:
        return (UNKNOWN, "There is no P/E ratio, which usually means a loss over the last 12 months."), 0, 0, text
    return None, pe, rate, text


def pe_against_growth(q: dict, years: list[dict]) -> Result:
    early, pe, rate, text = _pe_and_growth(q, years)
    if early:
        return early
    if rate <= 0:
        return FAIL, f"Profit per share shrank {-rate:.1f}% a year, while the P/E is {pe:.1f}."
    return (PASS if pe <= rate else FAIL if pe >= 2 * rate else MIXED), \
        f"{text}, while the P/E is {pe:.1f}: {pe / rate:.1f} times the growth rate."


def growth_plus_dividend(q: dict, years: list[dict]) -> Result:
    early, pe, rate, text = _pe_and_growth(q, years)
    if early:
        return early
    dividend = q["dividend_yield_pct"] or 0
    score = (rate + dividend) / pe
    return (PASS if score >= 1.5 else FAIL if score < 1 else MIXED), \
        f"({rate:.1f} growth + {dividend:.1f} dividend yield) ÷ {pe:.1f} P/E = {_num(score, 1, 1.5, digits=2)}."


def equity_share(q: dict, years: list[dict]) -> Result:
    ys = _have(years, "equity", "long_term_debt")
    if not ys:
        return NO_DATA
    y = ys[-1]
    if y["equity"] <= 0:
        return FAIL, "It owes more than everything it owns."
    share = y["equity"] / (y["equity"] + y["long_term_debt"]) * 100
    return (PASS if share >= 75 else FAIL if share <= 20 else MIXED), \
        f"{share:.0f}% equity and {100 - share:.0f}% long-term debt at the end of its {y['year_end'][:4]} accounts."


def buying_back(q: dict, years: list[dict]) -> Result:
    ys = _have(years, "shares")
    if len(ys) < 3:
        return NO_DATA
    change = (ys[-1]["shares"] / ys[0]["shares"] - 1) * 100
    if abs(change) > 45:
        return UNKNOWN, f"The share count changed {change:+.0f}%, which looks like a split or bonus issue."
    return (PASS if change <= -1 else FAIL if change > 3 else MIXED), \
        f"The number of shares changed {change:+.1f}% over {_span(ys)}."


# --------------------------------------------------------------------------- Ackman
def free_cash(q: dict, years: list[dict]) -> Result:
    ys = _have(years, "free_cash_flow", "net_income")
    if len(ys) < 3:
        return NO_DATA
    cash, profit = sum(y["free_cash_flow"] for y in ys), sum(y["net_income"] for y in ys)
    if cash <= 0:
        return FAIL, f"It spent more cash than it brought in over {_span(ys)}."
    negative = [y["year_end"][:4] for y in ys if y["free_cash_flow"] <= 0]
    if negative or profit <= 0:
        return MIXED, f"Free cash flow was positive overall, but negative in {', '.join(negative)}." if negative \
            else "Free cash flow was positive, but it made no profit overall."
    return (PASS if cash >= 0.8 * profit else MIXED), \
        f"Free cash flow was {cash / profit:.0%} of profit over {_span(ys)}, and positive every year."


def return_on_capital(q: dict, years: list[dict]) -> Result:
    ys = [y for y in _have(years, "net_income", "equity", "total_debt") if y["equity"] + y["total_debt"] > 0]
    if len(ys) < 3:
        return NO_DATA
    r = [y["net_income"] / (y["equity"] + y["total_debt"]) * 100 for y in ys]
    avg = sum(r) / len(r)
    return (PASS if avg >= 12 else FAIL if avg < 8 else MIXED), \
        f"Profit averaged {avg:.0f}% of debt plus equity over {_span(ys)} (yearly: {_list(r)})."


def repayable_debt(q: dict, years: list[dict]) -> Result:
    ys = _have(years, "free_cash_flow")
    if not ys or q["total_debt"] is None or q["total_cash"] is None:
        return NO_DATA
    net, cash = q["total_debt"] - q["total_cash"], ys[-1]["free_cash_flow"]
    if net <= 0:
        return PASS, "It holds more cash than debt."
    if cash <= 0:
        return FAIL, "It owes more than its cash, and has no free cash flow to repay it."
    n = net / cash
    return (PASS if n <= 4 else FAIL if n > 8 else MIXED), \
        f"Debt beyond its cash equals {_num(n, 4, 8)} years of free cash flow."


def durable_growth(q: dict, years: list[dict]) -> Result:
    rate, text = growth(years)
    if rate is None:
        return (FAIL if text.startswith("It made a loss") and "mean nothing" not in text else UNKNOWN), text
    if rate <= 0:
        return FAIL, f"Profit per share shrank {-rate:.1f}% a year."
    return (PASS if rate >= 10 else MIXED), text + "."


# --------------------------------------------------------------------------- Graham
def strong_finances(q: dict, years: list[dict]) -> Result:
    if q["sector"] == "Utilities":                     # he sets utilities a different test
        ys = _have(years, "equity", "total_debt")
        if not ys:
            return NO_DATA
        y = ys[-1]
        if y["equity"] <= 0:
            return FAIL, "It owes more than everything it owns."
        return (PASS if y["total_debt"] <= 2 * y["equity"] else FAIL), \
            f"Debt is {_num(y['total_debt'] / y['equity'], 2)} times equity. Graham allows a utility up to 2."
    ys = _have(years, "current_assets", "current_liabilities")
    if not ys or ys[-1]["current_liabilities"] <= 0:
        return NO_DATA
    y = ys[-1]
    ratio, spare = y["current_assets"] / y["current_liabilities"], y["current_assets"] - y["current_liabilities"]
    debt = y["long_term_debt"] or 0                    # Yahoo leaves the row out when there is none
    met = (ratio >= 2) + (debt <= spare)
    return (FAIL, MIXED, PASS)[met], (
        f"Current assets are {_num(ratio, 2)} times current liabilities, and long-term debt is "
        f"{'within' if debt <= spare else 'above'} its net current assets.")


def earnings_every_year(q: dict, years: list[dict]) -> Result:
    ys = _have(years, "net_income")
    if len(ys) < 3:
        return NO_DATA
    losses = [y["year_end"][:4] for y in ys if y["net_income"] <= 0]
    return (FAIL, f"It made a loss in {', '.join(losses)}.") if losses else \
        (PASS, f"Profitable every year over {_span(ys)}.")


def dividend_record(q: dict, years: list[dict]) -> Result:
    n = q.get("dividend_streak")
    if n is None:
        return NO_DATA
    if n == 0:
        return FAIL, "It paid no dividend in the last year."
    return (PASS if n >= 20 else MIXED if n >= 10 else FAIL), f"It has paid a dividend {n} years in a row."


def modest_growth(q: dict, years: list[dict]) -> Result:
    rate, text = growth(years)
    if rate is None:
        return (FAIL if text.startswith("It made a loss") and "mean nothing" not in text else UNKNOWN), text
    if rate <= 0:
        return FAIL, f"Profit per share shrank {-rate:.1f}% a year."
    return (PASS if rate >= 2.9 else FAIL), text + "."


def _average_pe(q: dict, years: list[dict]) -> tuple[Optional[float], Result]:
    """(price against the last three years' average profit, a result if that can't be worked out)"""
    ys = _have(years, "net_income")[-3:]
    if len(ys) < 3 or not q["market_cap"]:
        return None, NO_DATA
    if q["currency"] != q["financial_currency"]:
        return None, (UNKNOWN, "Its shares and its accounts are in different currencies.")
    profit = sum(y["net_income"] for y in ys) / 3
    return (q["market_cap"] / profit, NO_DATA) if profit > 0 else (None, (FAIL, "It made no profit on average over three years."))


def moderate_pe(q: dict, years: list[dict]) -> Result:
    pe, problem = _average_pe(q, years)
    return problem if pe is None else (
        PASS if pe <= 15 else FAIL, f"The price is {_num(pe, 15)} times its average profit of the last three years.")


def moderate_assets(q: dict, years: list[dict]) -> Result:
    pb = q["price_to_book"]
    if pb is None:
        return NO_DATA
    if pb <= 0:
        return FAIL, "It owes more than everything it owns."
    pe, problem = _average_pe(q, years)
    if pb <= 1.5:
        return PASS, f"The price is {_num(pb, 1.5)} times book value."
    if pe is None:
        return problem if problem[0] == UNKNOWN else (FAIL, f"The price is {_num(pb, 1.5)} times book value, and it has no profit to offset that.")
    return (PASS if pe * pb <= 22.5 else FAIL), \
        f"The price is {_num(pb, 1.5)} times book value. Multiplied by its P/E of {pe:.1f}, that is {_num(pe * pb, 22.5)}."


# --------------------------------------------------------------------------- the checklists
_LETTER_2014 = ("berkshire_2014", 22)
_LETTER_2007 = ("berkshire_2007", 5)
_ONE_UP = "lynch_1989_one-up-on-wall-street"
_PERSHING = ("pershing_2021", 7)
_GRAHAM = "graham_1973_the-intelligent-investor"
_QUALITIES = ("dominant market positions, substantial free cash flow generation, high returns on "
              "capital, pricing power, and strong balance sheets")

CRITERIA: dict[str, tuple[Criterion, ...]] = {
    "buffett": (
        Criterion("earnings", "Consistent earning power", Quote(*_LETTER_2014, "Demonstrated consistent earning power"),
                  "A profit every year, and no yearly fall above 20%.", "ours", consistent_earnings),
        Criterion("roe", "High returns on equity", Quote(
            "berkshire_1987", 4, "an average return on equity of over 20% in the ten years, 1977 through 1986, and no year worse than 15%"),
            "An average above 20% and no year below 15%. Buffett quotes these tests from Fortune, which used "
            "ten years; about four are available here.", "book", return_on_equity),
        Criterion("debt", "Little or no debt", Quote(
            *_LETTER_2014, "Businesses earning good returns on equity while employing little or no debt"),
            "Debt up to 50% of equity. Above 100% is a fail.", "ours", little_debt, financials=False),
    ),
    "lynch": (
        Criterion("peg", "P/E no higher than the growth rate", Quote(
            _ONE_UP, 207, "a p/e ratio that's half the growth rate is very positive, and one that's twice the growth rate is very negative"),
            "P/E at or below the growth rate. Twice the growth rate or more is a fail.", "book", pe_against_growth),
        Criterion("growth-dividend", "Growth plus dividend, compared with the P/E", Quote(
            _ONE_UP, 207, "Less than a 1 is poor, and 1.5 is okay, but what you're really looking for is a 2 or better"),
            "A score of 1.5 or more. Below 1 is a fail.", "book", growth_plus_dividend),
        Criterion("balance", "A normal or strong balance sheet", Quote(
            _ONE_UP, 210, "A normal corporate balance sheet has 75 percent equity and 25 percent debt"),
            "At least 75% equity. 20% or less, which Lynch calls weak, is a fail. Like Lynch, this ignores "
            "short-term debt.", "book", equity_share, financials=False),
        Criterion("buyback", "Buying back its shares", Quote(
            _ONE_UP, 146, "Buying back shares is the simplest and best way a company can reward its investors"),
            "At least 1% fewer shares than at the start. Over 3% more is a fail.", "ours", buying_back),
    ),
    "ackman": (
        Criterion("cash", "Substantial free cash flow", Quote(*_PERSHING, _QUALITIES),
                  "Positive every year, and at least 80% of profit overall.", "ours", free_cash, financials=False),
        Criterion("roc", "High returns on capital", Quote(*_PERSHING, _QUALITIES),
                  "Profit averaging at least 12% of debt plus equity. Below 8% is a fail.", "ours",
                  return_on_capital, financials=False),
        Criterion("balance", "A strong balance sheet", Quote(*_PERSHING, _QUALITIES),
                  "Debt beyond its cash could be repaid from 4 years of free cash flow. Over 8 is a fail.", "ours",
                  repayable_debt, financials=False),
        Criterion("growth", "Long-term durable growth", Quote(*_PERSHING, "long-term durable growth"),
                  "Profit per share growing at least 10% a year. Shrinking is a fail.", "ours", durable_growth),
    ),
    # His seven tests for the defensive investor. Size, the first, is under JUDGE: his figure is in 1972 dollars.
    "graham": (
        Criterion("finances", "A strong financial condition", Quote(
            _GRAHAM, 362, "current assets should be at least twice current liabilities"),
            "Current assets at least twice current liabilities, and long-term debt no higher than the "
            "difference between them. One of the two counts as partly met.", "book", strong_finances, financials=False),
        Criterion("stability", "Earnings every year", Quote(
            _GRAHAM, 362, "Some earnings for the common stock in each of the past ten years"),
            "No yearly loss. Graham asks for ten years; about four are available here.", "book", earnings_every_year),
        Criterion("dividends", "An unbroken dividend record", Quote(
            _GRAHAM, 362, "Uninterrupted payments for at least the past 20 years"),
            "20 years in a row. 10 to 19 counts as partly met.", "book", dividend_record),
        Criterion("growth", "Some growth in earnings", Quote(
            _GRAHAM, 362, "A minimum increase of at least one-third in per-share earnings in the past ten years"),
            "At least 2.9% a year, which adds up to one-third over ten years. About four years are available here.",
            "book", modest_growth),
        Criterion("pe", "A moderate P/E ratio", Quote(
            _GRAHAM, 363, "Current price should not be more than 15 times average"),
            "No more than 15 times the average profit of the last three years.", "book", moderate_pe),
        Criterion("assets", "A moderate price for its assets", Quote(
            _GRAHAM, 363, "the product of the multiplier times the ratio of price to book value should not exceed 22.5"),
            "No more than 1.5 times book value, or P/E times price-to-book no higher than 22.5.", "book", moderate_assets),
    ),
}

# What the investor also asks for and no figure can settle.
JUDGE: dict[str, tuple[tuple[str, Quote], ...]] = {
    "buffett": (
        ("Do you understand how it makes money?", Quote(*_LETTER_2007, "a business we understand")),
        ("What stops competitors from taking its profits?", Quote(*_LETTER_2007, "A truly great business must have an enduring \"moat\"")),
        ("Are its managers able and honest?", Quote(*_LETTER_2007, "able and trustworthy management")),
        ("Is the price sensible for what the business will earn?", Quote(*_LETTER_2007, "a sensible price tag")),
    ),
    "lynch": (
        ("Can you explain in two minutes why you want it and what could go wrong?", Quote(
            _ONE_UP, 180, "Before buying a stock, I like to be able to give a two-minute monologue")),
    ),
    "ackman": (
        ("Does it dominate its market, and can it raise prices?", Quote(*_PERSHING, _QUALITIES)),
        ("Is it simple and predictable?", Quote("pershing_2021", 3, "business quality, simplicity, predictability, and free-cash-flow generation")),
    ),
    "graham": (
        ("Is it large enough? He set $100 million of yearly sales in the early 1970s, worth several times that today.", Quote(
            _GRAHAM, 362, "not less than $100 million of annual sales for an industrial company")),
        ("Have you analysed it thoroughly, or are you speculating?", Quote(
            _GRAHAM, 32, "An investment operation is one which, upon thorough analysis")),
    ),
}

WHY_NOT = {
    "marks": "Howard Marks writes about price, risk and cycles, but sets no test that one company's figures could pass or fail.",
    "dalio": "Ray Dalio's texts here are about economies and mixing asset classes, not choosing companies.",
}
NOTE = ("One-off gains, sales of a business and accounting changes can distort these figures. "
        "Meeting the criteria is not a recommendation to buy.")


def _cite(quote: Quote) -> Optional[dict]:
    hit = find_quote(quote.doc, quote.page, quote.text)
    if hit is None:
        log.warning("quote not found in %s p.%s: %s", quote.doc, quote.page, quote.text)
    return hit


def is_fund(q: dict) -> bool:
    return q["type"] not in (None, "EQUITY")


def figures(company: str, *, dividends: bool) -> tuple[dict, list[dict]]:
    """(live quote, yearly accounts) for a name or ticker. Accounts that can't be fetched are left empty,
    which the criteria report as unknown. Raises SymbolNotFound or MarketUnavailable."""
    q = market.get_quote(market.resolve_symbol(company))
    if is_fund(q):
        return q, []
    try:
        years = market.get_years(q["symbol"])
    except market.MarketUnavailable:
        years = []
    if dividends:                        # only Graham asks for the dividend record
        try:
            q = {**q, "dividend_streak": market.get_dividend_streak(q["symbol"])}
        except market.MarketUnavailable:
            pass
    return q, years


def assess(persona_id: str, q: dict, years: list[dict]) -> dict:
    """{criteria, met, measured}"""
    criteria = []
    for c in CRITERIA[persona_id]:
        source = _cite(c.quote)
        if source is None:
            continue
        status, finding = (UNKNOWN, "Not meaningful for a bank or other financial company, where borrowing is the business.") \
            if q["sector"] == "Financial Services" and not c.financials else c.check(q, years)
        criteria.append({"id": c.id, "title": c.title, "status": status, "finding": finding, "rule": c.rule,
                         "cutoff": c.cutoff, "quote": c.quote.text, "citation": source})
    return {"criteria": criteria, "met": sum(c["status"] == PASS for c in criteria),
            "measured": sum(c["status"] != UNKNOWN for c in criteria)}


def build(company: str, persona_id: str) -> dict:
    """Blocks; call with asyncio.to_thread. Raises PersonaUnavailable, NoChecklist, NotACompany,
    SymbolNotFound or MarketUnavailable."""
    persona = get_persona(persona_id)
    if persona.id not in CRITERIA:
        raise NoChecklist(WHY_NOT.get(persona.id, f"There is no checklist for {persona.name} yet."))
    q, years = figures(company, dividends=persona.id == "graham")
    if is_fund(q):
        raise NotACompany(f"{q['name']} is a fund, and the checklist only works for companies.")
    return {
        "persona": persona.id, "persona_name": persona.name,
        "symbol": q["symbol"], "name": q["name"], "currency": q["currency"], "price": q["price"],
        "pe": q["pe"], "as_of": q["as_of"], "source": q["source"],
        **assess(persona.id, q, years),
        "judge": [{"question": text, "quote": quote.text, "citation": source}
                  for text, quote in JUDGE[persona.id] if (source := _cite(quote))],
        "years": years, "financial_currency": q["financial_currency"], "note": NOTE,
    }
