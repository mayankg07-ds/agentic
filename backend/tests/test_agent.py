"""Research agent: every branch of the graph, with a scripted LLM, search and market."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.core.llm import LLMResponse
from app.main import app
from app.services import agent, market, personas, rag

QUOTE = {
    "symbol": "ITC.NS", "name": "ITC Limited", "currency": "INR", "price": 296.6, "pe": 19.68,
    "forward_pe": 18.02, "earnings_yield_pct": 5.1, "peg": None, "price_to_book": 5.22,
    "market_cap": 3717278728192, "return_on_equity_pct": 26.8, "profit_margin_pct": 24.4,
    "earnings_growth_pct": -18.8, "revenue_growth_pct": 3.9, "debt_to_equity_pct": 0.68,
    "free_cash_flow": 152173494272, "dividend_yield_pct": 5.4, "week52_low": 252.8,
    "week52_high": 402.7, "financial_currency": "INR", "as_of": "2027-01-01 10:00 UTC",
    "source": "Yahoo Finance",
}


def hit(i, score=0.9, text="Price is what you pay; value is what you get."):
    return {"chunk_id": f"c{i}", "book": "Letter 2008", "author": "Warren Buffett", "page": i,
            "persona_tag": "buffett", "type": "text", "scope": "global", "passage": text, "score": score}


class Script:
    """Answers each kind of call in turn; the last reply of a kind repeats."""

    def __init__(self, plan="{}", answers=("Value matters [S1].",)):
        self.replies = {"plan": [plan], "answer": list(answers)}
        self.calls = []

    async def chat(self, messages, **kw):
        first = messages[0].content
        kind = "plan" if first.startswith("You plan") else "answer"
        self.calls.append((kind, messages))
        queue = self.replies[kind]
        reply = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(reply, Exception):
            raise reply
        return LLMResponse(reply, "fake")

    def count(self, kind):
        return sum(k == kind for k, _ in self.calls)


@pytest.fixture
def go(monkeypatch):
    monkeypatch.setattr(personas, "indexed_books", lambda: {"buffett": ["Letter 2008"]})
    monkeypatch.setattr(market, "resolve_symbol", lambda n: "ITC.NS")
    monkeypatch.setattr(market, "get_quote", lambda s: QUOTE)

    def _go(script, search=lambda q: [hit(1)], query="What is value?"):
        def fake_search(q, *, k=5, persona_tag=None, owner=None):
            return [] if persona_tag == rag.REFERENCE_TAG else search(q)
        monkeypatch.setattr(rag, "search", fake_search)
        monkeypatch.setattr(agent, "get_llm_client", lambda: script)
        r = asyncio.run(agent.run(query, "buffett"))
        return r, [t["step"] for t in r["trace"]]

    return _go


def test_simple_question_takes_the_short_path(go):
    s = Script()
    r, steps = go(s)
    assert steps == ["route", "plan", "search", "write", "check"]
    assert r["answer"] == "Value matters [1]." and not r["warnings"] and not r["refused"]
    assert len(s.calls) == 2


def test_live_figures_are_cited_like_any_source(go):
    s = Script(plan='{"searches": ["fair price"], "companies": ["ITC"], "macro": false}',
               answers=["The P/E is 19.7 [S1]. Price is what you pay [S2]."])
    r, steps = go(s, query="Would Buffett like ITC today?")
    assert "market" in steps and not r["warnings"]
    assert [(c["kind"], c["page"]) for c in r["citations"]] == [("market", None), ("investor", 1)]
    prompt = s.calls[-1][1][1].content
    assert "(live data)" in prompt and "Not available: PEG ratio" in prompt


@pytest.mark.parametrize("error, text", [
    (market.SymbolNotFound("x"), "No listed company found for Foo"),
    (market.MarketUnavailable("x"), "Live data for Foo is unavailable"),
    (RuntimeError("x"), "Live data for Foo is unavailable"),
])
def test_missing_market_data_is_reported_not_fatal(go, monkeypatch, error, text):
    def boom(_):
        raise error
    monkeypatch.setattr(market, "get_quote", boom)
    s = Script(plan='{"companies": ["Foo"]}')
    r, _ = go(s)
    assert r["answer"] and any(text in t["text"] for t in r["trace"])
    assert text in s.calls[-1][1][1].content        # the writer is told, so it won't guess


def test_invented_figure_is_sent_back_once(go):
    s = Script(answers=["It earned 47.3% [S1].", "It earned a lot [S1]."])
    r, steps = go(s)
    assert steps[-3:] == ["check", "revise", "check"] and not r["warnings"]
    assert "47.3" in s.calls[-1][1][-1].content


def test_stubborn_problem_stays_visible(go):
    s = Script(answers=["It earned 47.3% [S1]."])
    r, steps = go(s)
    assert steps.count("revise") == 1 and "47.3" in r["warnings"][0]


def test_refusal_is_recognised(go):
    r, steps = go(Script(answers=[f"{rag.REFUSAL_TAG} Nothing here about TikTok [S1]."]))
    assert r["refused"] and r["answer"].startswith("Nothing here") and "[" not in r["answer"]
    assert r["citations"] == [] and "revise" not in steps


def test_no_passages_at_all_is_a_refusal_without_an_answer_call(go):
    s = Script()
    r, _ = go(s, search=lambda q: [])
    assert r["refused"] and r["evidence"] == "none" and s.count("answer") == 0


@pytest.mark.parametrize("text, expected", [
    ('```json\n{"searches": ["a", "a", "b", "c"], "companies": [], "macro": true}\n```', (["a", "b"], [], True)),
    ('{"searches": "a", "companies": [1, "X"], "macro": "yes"}', ([], ["X"], False)),
    ("no json", ([], [], False)), ("{broken", ([], [], False)), ("[1]", ([], [], False)),
])
def test_plan_parsing_survives_bad_output(text, expected):
    p = agent.parse_plan(text)
    assert (p["searches"], p["companies"], p["macro"]) == expected


@pytest.mark.parametrize("answer, missing", [
    ("P/E of 19.7 and about 20", None),               # rounding
    ("worth INR 3.72 trillion [1][2]", None),         # as shown to the model
    ("three reasons: 1, 2 and 3", None),              # counting
    ("in 2008 it fell", None),                        # from the book title
    ("grew 12.5%", "12.5"),
    ("P/E of 19.9", "19.9"),
])
def test_number_check(answer, missing):
    out = rag.check_numbers(answer, [market.quote_source(QUOTE), hit(1)])
    assert (missing in out[0]) if missing else out == []


# ---- market module
@pytest.fixture
def yahoo(monkeypatch):
    market.clear_cache()
    calls = []

    def info(symbol):
        calls.append(symbol)
        return {"regularMarketPrice": 100.0, "trailingPE": -5.0, "currency": "USD"} if symbol != "BAD" else {}
    monkeypatch.setattr(market, "_yahoo_info", info)
    yield calls
    market.clear_cache()


def test_quote_is_cached_and_never_guesses(yahoo):
    q = market.get_quote("abc")
    market.get_quote("ABC")
    assert yahoo == ["ABC"] and q["peg"] is None
    assert q["earnings_yield_pct"] is None            # meaningless for a loss-maker
    assert "Share price: USD 100.0" in market.quote_source(q)["passage"]


def test_symbol_prefers_exact_ticker_and_skips_futures(monkeypatch):
    market.clear_cache()
    monkeypatch.setattr(market, "_yahoo_search", lambda n: [
        {"symbol": "X=F", "quoteType": "FUTURE"}, {"symbol": "AAA", "quoteType": "EQUITY"},
        {"symbol": "KO", "quoteType": "EQUITY"}])
    assert market.resolve_symbol("ko") == "KO" and market.resolve_symbol("Triple A") == "AAA"


def test_fred_error_never_contains_the_key(monkeypatch):
    def boom(url, params, timeout):
        raise RuntimeError(f"{url}?api_key={params['api_key']}")
    monkeypatch.setattr(market.httpx, "get", boom)
    with pytest.raises(market.MarketUnavailable) as e:
        market._fred("DGS10", "lin", "SECRET")
    assert "SECRET" not in str(e.value) and e.value.__suppress_context__


def test_market_endpoints(yahoo):
    c = TestClient(app)
    assert c.get("/api/v1/market/quote/abc").json()["data"]["price"] == 100.0
    r = c.get("/api/v1/market/quote/bad")
    assert r.status_code == 404 and r.json()["error"]["code"] == "SYMBOL_NOT_FOUND"


# ---- streaming
def lines(body):
    r = TestClient(app).post("/api/v1/chat/stream", json=body)
    return [json.loads(x) for x in r.text.splitlines()]


def test_stream_sends_steps_then_result(go):
    go(Script())                                      # installs the fakes
    events = lines({"query": "What is value?", "persona": "buffett"})
    assert [e["type"] for e in events] == ["step"] * 5 + ["result"]
    assert events[-1]["data"]["persona_name"] == "Warren Buffett"


def test_stream_reports_errors_in_band(go):
    go(Script())
    assert lines({"query": "x", "persona": "lynch"})[-1]["error"]["code"] == "PERSONA_UNAVAILABLE"
    with pytest.raises(rag.LLMFailed):
        go(Script(answers=[RuntimeError("down")]))
    assert lines({"query": "x", "persona": "buffett"})[-1]["error"]["code"] == "LLM_ERROR"
