"""Debate Mode: scripted LLM and search, no network."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.core.llm import LLMResponse
from app.main import app
from app.services import agent, debate, personas, rag

TEXT = {"buffett": "Price is what you pay; value is what you get.", "marks": "Risk is the chance of losing money."}


class Script:
    """Replies by kind of call and investor. A list is used up in turn, and its last item repeats."""

    def __init__(self, **replies):
        self.replies = {"plan": "{}", "judge": "1 Y\n2 Y\n3 Y\n4 Y", "summary": "**Where they agree**\nOn value [1].",
                        "opening": "A case [S1].", "rebuttal": "An answer [S1].", **replies}
        self.calls = []

    async def chat(self, messages, **kw):
        system = messages[0].content
        kind = ("plan" if system.startswith("You plan") else "judge" if system.startswith("You check") else
                "summary" if system.startswith("You are the neutral judge") else
                "rebuttal" if "This is a rebuttal" in system else "opening")
        who = "marks" if "tradition of Howard Marks" in system else "buffett"
        self.calls.append((kind, who, messages))
        r = self.replies.get(f"{kind}_{who}", self.replies[kind])
        if isinstance(r, list):
            r = r.pop(0) if len(r) > 1 else r[0]
        if isinstance(r, Exception):
            raise r
        return LLMResponse(r, "fake")

    def of(self, kind, who=None):
        return [m for k, w, m in self.calls if k == kind and who in (None, w)]


@pytest.fixture
def use(monkeypatch):
    monkeypatch.setattr(personas, "indexed_books", lambda: {"buffett": ["L"], "marks": ["R"]})
    searched = []

    def _use(script, empty=()):
        def search(q, *, k=5, persona_tag=None, owner=None):
            searched.append((persona_tag, q))
            if persona_tag in empty:
                return []
            return [{"chunk_id": f"{persona_tag}-1", "book": f"Book of {persona_tag}", "author": persona_tag, "page": 3,
                     "persona_tag": persona_tag, "type": "text", "scope": "global", "passage": TEXT[persona_tag],
                     "score": 0.9}]
        monkeypatch.setattr(rag, "search", search)
        monkeypatch.setattr(agent, "get_llm_client", lambda: script)
        return script, searched
    return _use


def run(topic="Is a low price enough?"):
    r = asyncio.run(debate.run(topic, "buffett", "marks"))
    return r, [(t["round"], t["persona"]) for t in r["transcript"]]


def test_full_debate_in_order(use):
    s, _ = use(Script())
    r, order = run()
    assert order == [("opening", "buffett"), ("opening", "marks"), ("rebuttal", "buffett"), ("rebuttal", "marks")]
    assert r["verdict"]["answer"] == "**Where they agree**\nOn value." and r["verdict"]["faithfulness"] == 1.0
    assert all(t["faithfulness"] == 1.0 and t["citations"] for t in r["transcript"])


def test_each_side_sees_only_its_own_texts(use):
    s, searched = use(Script())
    r, _ = run()
    assert {tag for tag, _ in searched} == {"buffett", "marks"}        # no textbooks
    for t in r["transcript"]:
        assert {c["author"] for c in t["citations"]} == {t["persona"]}
    for who, other in (("buffett", "marks"), ("marks", "buffett")):
        for m in s.of("opening", who) + s.of("rebuttal", who):
            assert TEXT[who] in m[1].content and TEXT[other] not in m[1].content


def test_rebuttal_answers_the_other_opening(use):
    s, searched = use(Script(opening_marks="Risk comes first [S1]."))
    run()
    assert "<other_side>\nRisk comes first.\n</other_side>" in s.of("rebuttal", "buffett")[0][1].content
    assert ("buffett", "Risk comes first.") in searched


def test_reporting_the_other_side_is_not_called_invented(use):
    s, _ = use(Script(opening_marks="Returns fell by 47% [S1].", rebuttal_buffett="The 47% fall is real [S1]."))
    r, _ = run()
    assert r["transcript"][2]["warnings"] == []
    sources = [m[1].content for m in s.of("judge") if "The 47% fall is real" in m[1].content][0]
    assert "The case made from Howard Marks's texts" in sources


def test_one_silent_side_skips_rebuttals(use):
    s, _ = use(Script(), empty=("marks",))
    r, order = run()
    assert order == [("opening", "buffett"), ("opening", "marks")] and r["transcript"][1]["refused"]
    assert "Had nothing to say" in s.of("summary")[0][1].content and r["verdict"]


def test_two_silent_sides_end_without_a_judge(use):
    s, _ = use(Script(opening=f"{rag.REFUSAL_TAG} Not covered."))
    r, order = run()
    assert len(order) == 2 and r["verdict"] is None and not s.of("summary")


def test_unsupported_turn_is_rewritten_once(use):
    s, _ = use(Script(opening_buffett=["Made up [S1].", "A case [S1]."], judge=["1 N invented", "1 Y"]))
    r, _ = run()
    assert len(s.of("opening", "buffett")) + len(s.of("opening", "marks")) == 3
    assert all(not t["unsupported"] for t in r["transcript"])


def test_live_figures_are_fetched_once_for_both(use, monkeypatch):
    from app.services import market
    asked = []
    monkeypatch.setattr(market, "resolve_symbol", lambda n: asked.append(n) or "KO")
    monkeypatch.setattr(market, "get_quote", lambda s: (_ for _ in ()).throw(market.MarketUnavailable("x")))
    s, _ = use(Script(plan='{"companies": ["Coca-Cola"]}'))
    run()
    assert asked == ["Coca-Cola"]
    assert all("Live data for Coca-Cola is unavailable" in m[1].content for m in s.of("opening"))


@pytest.mark.parametrize("second, refused", [("It meets the value test [S2].", False), (f"{rag.REFUSAL_TAG} Still no.", True)])
def test_refusal_despite_figures_and_strong_passages_gets_one_more_try(use, monkeypatch, second, refused):
    from app.services import market
    monkeypatch.setattr(market, "resolve_symbol", lambda n: "KO")
    monkeypatch.setattr(market, "get_quote", lambda s: s)
    monkeypatch.setattr(market, "quote_source", lambda q: {
        "chunk_id": "market-KO", "book": "Live data: KO", "author": "Yahoo", "page": None, "persona_tag": "market",
        "type": "text", "scope": "live", "passage": "P/E is high", "score": 1.0})
    s, _ = use(Script(plan='{"companies": ["KO"]}', opening_buffett=[f"{rag.REFUSAL_TAG} No rule.", second]))
    r, _ = run()
    assert len(s.of("opening", "buffett")) == 2 and r["transcript"][0]["refused"] is refused


def test_price_questions_search_each_investors_own_yardstick(use, monkeypatch):
    from app.services import market
    monkeypatch.setattr(market, "resolve_symbol", lambda n: (_ for _ in ()).throw(market.SymbolNotFound("x")))
    _, searched = use(Script())
    run()
    tests = {(p, q) for p in TEXT for q in personas.PERSONAS[p].price_tests}
    assert not tests & set(searched)
    _, searched = use(Script(plan='{"companies": ["Coca-Cola"]}'))
    run()
    assert tests <= set(searched)


@pytest.mark.parametrize("raw, want", [
    ("Peter Lynch’s texts do not mention Coca-Cola directly, so this is an inference from his principles. Next.",
     "This is an inference from his principles. Next."),
    ("Warren Buffett's texts do not give a P/E rule, so it can't be applied.",
     "The passages found here do not give a P/E rule, so it can't be applied."),
    ("The yield is 3.6%, but Buffett’s texts do not say if that is good.",
     "The yield is 3.6%, but the passages found here do not say if that is good."),
    ("Its yield is 3.6%, but Buffett's texts give no rule for that.",
     "Its yield is 3.6%, but the passages found here give no rule for that."),
    ("Buffett does not buy turnarounds.", "Buffett does not buy turnarounds."),
])
def test_claims_about_what_the_texts_leave_out_are_limited(raw, want):
    assert debate.soften(raw) == want


def post(path="/api/v1/debate/stream", **body):
    return TestClient(app).post(path, json={"topic": "x", "persona_a": "buffett", "persona_b": "marks", **body})


def test_stream_sends_turns_as_they_finish(use):
    use(Script())
    events = [json.loads(x) for x in post().text.splitlines()]
    assert [e["type"] for e in events].count("turn") == 4 and events[-1]["type"] == "result"
    assert len(events[-1]["data"]["transcript"]) == 4


@pytest.mark.parametrize("body, code", [({"persona_b": "buffett"}, "SAME_PERSONA"), ({"persona_b": "graham"}, "PERSONA_UNAVAILABLE")])
def test_bad_pairs_are_explained(use, body, code):
    use(Script())
    assert json.loads(post(**body).text)["error"]["code"] == code
    r = post("/api/v1/debate", **body)
    assert r.status_code == 400 and r.json()["error"]["code"] == code


def test_blank_topic_is_rejected(use):
    assert post(topic="  ").status_code == 422


def test_model_failure_is_reported(use):
    use(Script(summary=RuntimeError("down")))
    assert json.loads(post().text.splitlines()[-1])["error"]["code"] == "LLM_ERROR"
