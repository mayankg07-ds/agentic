"""Buy checklist: every rule at its boundaries, then the service and endpoint with fake data."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import checklist as c
from app.services import market, personas

QUOTE = {"symbol": "ABC", "name": "ABC Ltd", "currency": "USD", "price": 10.0, "pe": 20.0, "as_of": "2026-12-31",
         "source": "Yahoo Finance", "type": "EQUITY", "sector": "Industrials", "financial_currency": "USD",
         "debt_to_equity_pct": 40.0, "dividend_yield_pct": 2.0, "total_debt": 100.0, "total_cash": 20.0,
         "market_cap": 1500.0, "price_to_book": 1.0}


def q(**kw):
    return {**QUOTE, **kw}


def years(**rows):
    """years(net_income=[...], equity=[...]); anything not given is None."""
    n = len(next(iter(rows.values())))
    keys = ("net_income", "equity", "total_debt", "long_term_debt", "free_cash_flow", "shares",
            "current_assets", "current_liabilities")
    return [{"year_end": f"{2022 + i}-12-31", **{k: rows[k][i] if k in rows else None for k in keys}} for i in range(n)]


def growing(rate, n=4, shares=10.0):
    return years(net_income=[100 * (1 + rate) ** i for i in range(n)], shares=[shares] * n)


@pytest.mark.parametrize("check, live, accounts, want", [
    (c.consistent_earnings, q(), years(net_income=[10, 9, 11]), "pass"),
    (c.consistent_earnings, q(), years(net_income=[10, 7, 11]), "mixed"),
    (c.consistent_earnings, q(), years(net_income=[10, -1, 11]), "fail"),
    (c.consistent_earnings, q(), years(net_income=[10, 11]), "unknown"),
    (c.return_on_equity, q(), years(net_income=[21, 22, 23], equity=[100] * 3), "pass"),
    (c.return_on_equity, q(), years(net_income=[14, 30, 30], equity=[100] * 3), "mixed"),      # one year below 15%
    (c.return_on_equity, q(), years(net_income=[17, 17, 17], equity=[100] * 3), "mixed"),
    (c.return_on_equity, q(), years(net_income=[10, 12, 14], equity=[100] * 3), "fail"),
    (c.return_on_equity, q(), years(net_income=[10, 12, 14], equity=[100, -5, 100]), "unknown"),
    (c.little_debt, q(debt_to_equity_pct=50), [], "pass"),
    (c.little_debt, q(debt_to_equity_pct=100), [], "mixed"),
    (c.little_debt, q(debt_to_equity_pct=101), [], "fail"),
    (c.little_debt, q(debt_to_equity_pct=None), [], "unknown"),
    (c.little_debt, q(debt_to_equity_pct=None), years(equity=[-5]), "fail"),
    (c.pe_against_growth, q(pe=19), growing(.20), "pass"),
    (c.pe_against_growth, q(pe=30), growing(.20), "mixed"),
    (c.pe_against_growth, q(pe=41), growing(.20), "fail"),
    (c.pe_against_growth, q(pe=10), growing(-.05), "fail"),
    (c.pe_against_growth, q(pe=None), growing(.20), "unknown"),
    (c.pe_against_growth, q(), years(net_income=[10, 5, -1], shares=[1] * 3), "fail"),
    (c.pe_against_growth, q(), years(net_income=[-1, 5, 10], shares=[1] * 3), "unknown"),
    (c.growth_plus_dividend, q(pe=10, dividend_yield_pct=3), growing(.1201), "pass"),           # Lynch's own example: 1.5
    (c.growth_plus_dividend, q(pe=14, dividend_yield_pct=3), growing(.12), "mixed"),
    (c.growth_plus_dividend, q(pe=16, dividend_yield_pct=None), growing(.12), "fail"),
    (c.equity_share, q(), years(equity=[75], long_term_debt=[25]), "pass"),
    (c.equity_share, q(), years(equity=[50], long_term_debt=[50]), "mixed"),
    (c.equity_share, q(), years(equity=[20], long_term_debt=[80]), "fail"),                     # his "weak balance sheet"
    (c.equity_share, q(), years(equity=[-1], long_term_debt=[80]), "fail"),
    (c.equity_share, q(), years(equity=[1]), "unknown"),
    (c.buying_back, q(), years(shares=[100, 99, 98]), "pass"),
    (c.buying_back, q(), years(shares=[100, 100, 100]), "mixed"),
    (c.buying_back, q(), years(shares=[100, 102, 104]), "fail"),
    (c.buying_back, q(), years(shares=[100, 100, 200]), "unknown"),                             # a split
    (c.free_cash, q(), years(free_cash_flow=[8, 8, 8], net_income=[10] * 3), "pass"),
    (c.free_cash, q(), years(free_cash_flow=[7, 7, 7], net_income=[10] * 3), "mixed"),
    (c.free_cash, q(), years(free_cash_flow=[30, -1, 9], net_income=[10] * 3), "mixed"),
    (c.free_cash, q(), years(free_cash_flow=[1, -9, 2], net_income=[10] * 3), "fail"),
    (c.return_on_capital, q(), years(net_income=[12] * 3, equity=[50] * 3, total_debt=[50] * 3), "pass"),
    (c.return_on_capital, q(), years(net_income=[9] * 3, equity=[50] * 3, total_debt=[50] * 3), "mixed"),
    (c.return_on_capital, q(), years(net_income=[7] * 3, equity=[50] * 3, total_debt=[50] * 3), "fail"),
    (c.repayable_debt, q(total_debt=10), years(free_cash_flow=[1]), "pass"),
    (c.repayable_debt, q(), years(free_cash_flow=[20]), "pass"),
    (c.repayable_debt, q(), years(free_cash_flow=[15]), "mixed"),
    (c.repayable_debt, q(), years(free_cash_flow=[9]), "fail"),
    (c.repayable_debt, q(), years(free_cash_flow=[-1]), "fail"),
    (c.durable_growth, q(), growing(.101), "pass"),
    (c.durable_growth, q(), growing(.03), "mixed"),
    (c.durable_growth, q(), growing(-.03), "fail"),
    (c.strong_finances, q(), years(current_assets=[20], current_liabilities=[10], long_term_debt=[10]), "pass"),
    (c.strong_finances, q(), years(current_assets=[20], current_liabilities=[10]), "pass"),              # no debt row
    (c.strong_finances, q(), years(current_assets=[20], current_liabilities=[10], long_term_debt=[11]), "mixed"),
    (c.strong_finances, q(), years(current_assets=[19], current_liabilities=[10], long_term_debt=[11]), "fail"),
    (c.strong_finances, q(), years(equity=[1]), "unknown"),
    (c.strong_finances, q(sector="Utilities"), years(equity=[10], total_debt=[20]), "pass"),
    (c.strong_finances, q(sector="Utilities"), years(equity=[10], total_debt=[21]), "fail"),
    (c.earnings_every_year, q(), years(net_income=[10, 2, 9]), "pass"),
    (c.earnings_every_year, q(), years(net_income=[10, 0, 9]), "fail"),
    (c.dividend_record, q(dividend_streak=20), [], "pass"),
    (c.dividend_record, q(dividend_streak=19), [], "mixed"),
    (c.dividend_record, q(dividend_streak=9), [], "fail"),
    (c.dividend_record, q(dividend_streak=0), [], "fail"),
    (c.dividend_record, q(), [], "unknown"),
    (c.modest_growth, q(), growing(.0295), "pass"),
    (c.modest_growth, q(), growing(.02), "fail"),
    (c.moderate_pe, q(), years(net_income=[1, 100, 100, 100]), "pass"),                                 # exactly 15
    (c.moderate_pe, q(), years(net_income=[500, 90, 100, 100]), "fail"),                                # last three only
    (c.moderate_pe, q(financial_currency="TWD"), years(net_income=[100] * 3), "unknown"),
    (c.moderate_pe, q(), years(net_income=[-9, -9, -9]), "fail"),
    (c.moderate_assets, q(price_to_book=1.5), [], "pass"),
    (c.moderate_assets, q(market_cap=900, price_to_book=2.5), years(net_income=[100] * 3), "pass"),     # his own example
    (c.moderate_assets, q(market_cap=900, price_to_book=2.6), years(net_income=[100] * 3), "fail"),
    (c.moderate_assets, q(price_to_book=-3.0), years(net_income=[100] * 3), "fail"),
])
def test_rules(check, live, accounts, want):
    status, finding = check(live, accounts)
    assert status == want, finding
    assert finding.endswith(".") and "-0%" not in finding


@pytest.mark.parametrize("value, limits, shown", [
    (15.003, [15], "15.003"), (15.04, [15], "15.04"), (15, [15], "15.0"), (17.26, [15], "17.3"), (1.96, [2], "1.96")])
def test_rounding_never_hides_why_a_test_was_missed(value, limits, shown):
    assert c._num(value, *limits) == shown


def test_growth_is_per_share():
    """Profit doubled, but so did the share count: no growth for a shareholder."""
    rate, _ = c.growth(years(net_income=[10, 15, 20], shares=[1, 1.5, 2]))
    assert rate == pytest.approx(0)


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(personas, "indexed_books", lambda: {"buffett": ["L"], "marks": ["M"], "ackman": ["P"]})
    monkeypatch.setattr(c, "find_quote", lambda doc, page, text: {"chunk_id": doc, "book": doc, "page": page})
    monkeypatch.setattr(market, "resolve_symbol", lambda n: "ABC")
    monkeypatch.setattr(market, "get_quote", lambda s: QUOTE)
    monkeypatch.setattr(market, "get_years", lambda s: years(net_income=[21, 22, 23], equity=[100] * 3))
    return monkeypatch


def post(**body):
    return TestClient(app).post("/api/v1/checklist", json={"company": "abc", "persona": "buffett", **body})


def test_checklist(fake):
    d = post().json()["data"]
    assert [x["status"] for x in d["criteria"]] == ["pass"] * 3 and (d["met"], d["measured"]) == (3, 3)
    assert all(x["citation"] and x["quote"] and x["cutoff"] in ("book", "ours") for x in d["criteria"]) and d["judge"]


def test_bank_criteria_that_mean_nothing_are_not_counted(fake):
    fake.setattr(market, "get_quote", lambda s: q(sector="Financial Services"))
    d = post().json()["data"]
    assert d["criteria"][2]["status"] == "unknown" and (d["met"], d["measured"]) == (2, 2)


def test_missing_accounts_are_unknown_not_failed(fake):
    def down(s):
        raise market.MarketUnavailable("x")
    fake.setattr(market, "get_years", down)
    assert [x["status"] for x in post().json()["data"]["criteria"]] == ["unknown", "unknown", "pass"]


def test_criterion_without_its_source_is_left_out(fake):
    fake.setattr(c, "find_quote", lambda doc, page, text: None if doc == "berkshire_1987" else {"chunk_id": doc})
    assert [x["id"] for x in post().json()["data"]["criteria"]] == ["earnings", "debt"]


def test_errors_are_explained(fake):
    def check(status, code, **body):
        r = post(**body)
        assert (r.status_code, r.json()["error"]["code"]) == (status, code)
    check(400, "NO_CHECKLIST", persona="marks")
    check(400, "PERSONA_UNAVAILABLE", persona="lynch")
    fake.setattr(market, "get_quote", lambda s: q(type="ETF"))
    check(400, "NOT_A_COMPANY")

    def missing(n):
        raise market.SymbolNotFound("No listed company found for 'abc'.")
    fake.setattr(market, "resolve_symbol", missing)
    check(404, "SYMBOL_NOT_FOUND")
    assert post(company="  ").status_code == 422


def test_yearly_accounts_are_sorted_and_empty_ones_not_cached(monkeypatch):
    market.clear_cache()
    replies = [{}, {"2025-12-31": {"Net Income": 2.0}, "2024-12-31": {"Net Income": 1.0}, "2021-12-31": {"Total Debt": 5.0}}]
    monkeypatch.setattr(market, "_yahoo_years", lambda s: replies.pop(0))
    with pytest.raises(market.MarketUnavailable):
        market.get_years("abc")
    assert [(y["year_end"], y["net_income"], y["equity"]) for y in market.get_years("abc")] == [
        ("2024-12-31", 1.0, None), ("2025-12-31", 2.0, None)]
    market.clear_cache()


@pytest.mark.parametrize("years_ago, want", [([0, 1, 2], 3), ([1, 2], 2), ([2, 3], 0), ([0, 1, 3], 2), ([], 0)])
def test_dividend_streak(monkeypatch, years_ago, want):
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).year
    market.clear_cache()
    monkeypatch.setattr(market, "_yahoo_dividend_years", lambda s: {now - n for n in years_ago})
    assert market.get_dividend_streak("abc") == want
    market.clear_cache()


def test_every_quote_is_on_its_page():
    """Against the real index, so it only runs where the books have been added."""
    from app.services.retrieval import indexed_books
    books = indexed_books()
    quotes = [(p, x.quote) for p in c.CRITERIA for x in c.CRITERIA[p]] + [(p, x[1]) for p in c.JUDGE for x in c.JUDGE[p]]
    quotes = [x for p, x in quotes if books.get(p)]
    if not quotes:
        pytest.skip("no books indexed")
    assert [x for x in quotes if c.find_quote(x.doc, x.page, x.text) is None] == []
