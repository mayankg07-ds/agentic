"""Portfolio check: same results as the checklist, and nothing odd when a holding can't be checked."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import checklist, market, personas
from tests.test_checklist import q, years

COMPANIES = {
    "AAA": q(symbol="AAA", name="Aaa", price=10.0, currency="USD"),
    "BBB.NS": q(symbol="BBB.NS", name="Bbb", price=100.0, currency="INR", debt_to_equity_pct=300.0),
    "FND": q(symbol="FND", name="Index fund", price=50.0, type="ETF"),
}
NAMES = {"aaa": "AAA", "aaa inc": "AAA", "bbb": "BBB.NS", "fund": "FND"}


@pytest.fixture
def fake(monkeypatch):
    def resolve(name):
        if name.lower() not in NAMES:
            raise market.SymbolNotFound(f"No listed company found for '{name}'.")
        return NAMES[name.lower()]

    market.clear_cache()
    monkeypatch.setattr(personas, "indexed_books", lambda: {t: ["x"] for t in ("buffett", "lynch", "ackman", "graham")})
    monkeypatch.setattr(checklist, "find_quote", lambda doc, page, text: {"chunk_id": doc, "book": doc, "page": page})
    monkeypatch.setattr(market, "resolve_symbol", resolve)
    monkeypatch.setattr(market, "get_quote", lambda s: COMPANIES[s])
    monkeypatch.setattr(market, "get_years", lambda s: years(net_income=[21, 22, 23], equity=[100] * 3, shares=[10] * 3))
    monkeypatch.setattr(market, "get_dividend_streak", lambda s: 25)
    monkeypatch.setattr(market, "_yahoo_info", lambda s: {"regularMarketPrice": {"USDINR=X": 100.0, "USDGBP=X": 0.5}.get(s)})
    yield monkeypatch
    market.clear_cache()


def post(*holdings):
    return TestClient(app).post("/api/v1/portfolio", json={"holdings": [
        h if isinstance(h, dict) else {"company": h[0], "shares": h[1]} for h in holdings]})


def test_same_results_as_the_checklist(fake):
    d = post({"company": "aaa"}, {"company": "bbb"}).json()["data"]
    assert [i["id"] for i in d["investors"]] == ["buffett", "lynch", "ackman", "graham"]
    for row in d["holdings"]:
        for pid, c in row["checks"].items():
            full = checklist.build(row["name"], pid)
            assert (c["met"], c["measured"]) == (full["met"], full["measured"])
            assert [x["status"] for x in c["criteria"]] == [x["status"] for x in full["criteria"]]
    for i in d["investors"]:
        assert i["met"] == sum(r["checks"][i["id"]]["met"] for r in d["holdings"])
        assert i["measured"] == sum(r["checks"][i["id"]]["measured"] for r in d["holdings"])


def test_weights_use_one_currency(fake):
    d = post(("aaa", 30), ("bbb", 100)).json()["data"]            # $300, and 10,000 rupees = $100
    assert [(r["value"], r["weight_pct"]) for r in d["holdings"]] == [(300, 75.0), (10000, 25.0)]
    assert d["why_no_weights"] is None


def test_weights_need_every_share_count_and_rate(fake):
    d = post(("aaa", 30), {"company": "bbb"}).json()["data"]
    assert [r["weight_pct"] for r in d["holdings"]] == [None, None] and "number of shares" in d["why_no_weights"]
    fake.setattr(market, "_yahoo_info", lambda s: {})
    d = post(("aaa", 30), ("bbb", 1)).json()["data"]
    assert d["holdings"][0]["weight_pct"] is None and "exchange rates" in d["why_no_weights"]


def test_pence_are_hundredths_of_a_pound(fake):
    assert market.get_usd_rate("GBp") == pytest.approx(0.02) and market.get_usd_rate("GBP") == pytest.approx(2)


def test_one_company_entered_twice_is_one_holding(fake):
    d = post(("aaa", 10), ("Aaa Inc", 5)).json()["data"]
    assert [r["shares"] for r in d["holdings"]] == [15]


def test_funds_count_in_the_weights_but_are_not_checked(fake):
    d = post(("aaa", 5), ("fund", 1)).json()["data"]
    fund = d["holdings"][1]
    assert fund["checks"] == {} and "fund" in fund["not_checked"] and fund["weight_pct"] == 50.0


def test_an_unknown_company_does_not_stop_the_rest(fake):
    d = post(("aaa", 1), ("nonsense", 1)).json()["data"]
    assert [r["symbol"] for r in d["holdings"]] == ["AAA"] and d["holdings"][0]["weight_pct"] == 100
    assert d["failed"] == [{"company": "nonsense", "message": "No listed company found for 'nonsense'."}]
    assert post(("nonsense", 1)).json()["data"]["holdings"] == []


@pytest.mark.parametrize("holdings", [[], [{"company": " "}], [{"company": "aaa", "shares": 0}],
                                      [{"company": "aaa", "shares": -1}], [{"company": "aaa"}] * 16])
def test_bad_input(fake, holdings):
    assert post(*holdings).status_code == 422
