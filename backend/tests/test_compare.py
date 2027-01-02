"""Compare investors: scripted LLM and search, no network."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.core.llm import LLMResponse
from app.main import app
from app.services import agent, compare, market, personas, rag

IDS = ["buffett", "marks", "lynch"]
TEXT = {"buffett": "Price is what you pay; value is what you get.", "marks": "Risk is the chance of losing money.",
        "lynch": "Know what you own, and know why you own it."}
NAMES = {"Warren Buffett": "buffett", "Howard Marks": "marks", "Peter Lynch": "lynch"}


class Script:
    def __init__(self, plan="{}", summary="**Where they agree**\nOn value.", **answers):
        self.plan, self.summary, self.answers, self.calls = plan, summary, answers, []

    async def chat(self, messages, **kw):
        system = messages[0].content
        kind = ("plan" if system.startswith("You plan") else "judge" if system.startswith("You check") else
                "summary" if system.startswith("You are the neutral editor") else "answer")
        who = next((i for n, i in NAMES.items() if f"tradition of {n}" in system), None)
        self.calls.append((kind, who, messages))
        if kind == "answer" and who == "buffett":
            await asyncio.sleep(.02)                       # finishes last, but was picked first
        r = {"plan": self.plan, "judge": "1 Y\n2 Y\n3 Y", "summary": self.summary}.get(
            kind, self.answers.get(who, "A reason [S1]."))
        if isinstance(r, Exception):
            raise r
        return LLMResponse(r, "fake")

    def of(self, kind, who=None):
        return [m for k, w, m in self.calls if k == kind and who in (None, w)]


@pytest.fixture
def use(monkeypatch):
    monkeypatch.setattr(personas, "indexed_books", lambda: {i: ["B"] for i in IDS})

    def _use(script, empty=()):
        def search(q, *, k=5, persona_tag=None, owner=None):
            return [] if persona_tag in empty else [
                {"chunk_id": f"{persona_tag}-1", "book": "B", "author": persona_tag, "page": 3, "persona_tag": persona_tag,
                 "type": "text", "scope": "global", "passage": TEXT[persona_tag], "score": .9}]
        monkeypatch.setattr(rag, "search", search)
        monkeypatch.setattr(agent, "get_llm_client", lambda: script)
        return script
    return _use


def run(ids=IDS, q="What matters most?"):
    return asyncio.run(compare.run(q, ids))


def test_answers_keep_the_picked_order_and_are_checked(use):
    use(Script())
    r = run()
    assert [a["persona"] for a in r["answers"]] == IDS
    assert all(a["citations"] and a["faithfulness"] == 1.0 for a in r["answers"])
    assert r["summary"]["answer"].startswith("**Where they agree**") and r["summary"]["faithfulness"] == 1.0


def test_everyone_sees_only_their_own_texts(use):
    s = use(Script())
    for a in run()["answers"]:
        assert {c["author"] for c in a["citations"]} == {a["persona"]}
    for who in IDS:
        prompt = s.of("answer", who)[0][1].content
        assert TEXT[who] in prompt and not any(TEXT[x] in prompt for x in IDS if x != who)


def test_summary_sees_only_the_answers(use):
    s = use(Script(marks="Risk comes first [S1]."))
    run()
    said = s.of("summary")[0][1].content
    assert "## Howard Marks\nRisk comes first." in said and TEXT["marks"] not in said


def test_live_figures_are_fetched_once_for_everyone(use, monkeypatch):
    asked = []
    source = {"chunk_id": "live:KO", "book": "Live data: KO", "author": "Yahoo", "page": None, "persona_tag": "market",
              "type": "market", "scope": "market", "passage": "P/E 27.", "score": 1.0}
    monkeypatch.setattr(market, "resolve_symbol", lambda n: "KO")
    monkeypatch.setattr(market, "get_quote", lambda s: asked.append(s))
    monkeypatch.setattr(market, "quote_source", lambda q: source)
    s = use(Script(plan='{"companies": ["KO"]}'))
    run()
    assert asked == ["KO"] and all("P/E 27." in s.of("answer", w)[0][1].content for w in IDS)


@pytest.mark.parametrize("empty, summed", [(("marks",), True), (("marks", "lynch"), False)])
def test_silent_investors(use, empty, summed):
    s = use(Script(), empty=empty)
    r = run()
    assert [a["persona"] for a in r["answers"] if a["refused"]] == list(empty)
    assert bool(r["summary"]) == summed == bool(s.of("summary"))
    if summed:
        assert "Had nothing to say" in s.of("summary")[0][1].content


def test_stream_sends_each_answer_when_ready(use):
    use(Script())

    async def go():
        return [e async for e in compare.stream("q", IDS)]
    events = asyncio.run(go())
    assert [e["data"]["persona"] for e in events if e["type"] == "answer"][-1] == "buffett"
    assert events[-1]["type"] == "result" and len(events[-1]["data"]["trace"]) == sum(e["type"] == "step" for e in events)


def test_http(use):
    use(Script())
    client, url = TestClient(app), "/api/v1/compare"
    good = {"question": "What matters?", "personas": IDS[:2]}
    assert len(client.post(url, json=good).json()["data"]["answers"]) == 2
    for body, code in (({"personas": ["buffett", "buffett"]}, "SAME_PERSONA"), ({"personas": ["buffett", "dalio"]}, "PERSONA_UNAVAILABLE")):
        r = client.post(url, json={**good, **body})
        assert r.status_code == 400 and r.json()["error"]["code"] == code
    for body in ({"personas": ["buffett"]}, {"personas": IDS + ["dalio"]}, {"question": "  "}):
        assert client.post(url, json={**good, **body}).status_code == 422
    use(Script(marks=RuntimeError("down")))
    last = json.loads(client.post(url + "/stream", json=good).text.splitlines()[-1])
    assert last["error"]["code"] == "LLM_ERROR"
