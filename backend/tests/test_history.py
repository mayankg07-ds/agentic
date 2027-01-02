"""Chat history and follow-up questions. Uses an in-memory stand-in, never the real database."""

import asyncio
import copy
import json

import pytest
from fastapi.testclient import TestClient

from app.core.llm import LLMResponse
from app.main import app
from app.services import agent, history, personas, rag

ME, OTHER = "session-me-123", "session-other-456"


class FakeCollection:
    """Just the operations history.py uses."""

    def __init__(self):
        self.docs, self.broken, self.calls = {}, False, 0

    def _find(self, where):
        self.calls += 1
        if self.broken:
            raise ConnectionError("mongodb://user:secret@host is down")
        return [d for d in self.docs.values() if all(d.get(k) == v for k, v in where.items())]

    async def create_index(self, keys):
        pass

    async def find_one(self, where, projection=None):
        found = copy.deepcopy(self._find(where)[:1])
        if found and projection:
            found[0]["turns"] = found[0]["turns"][projection["turns"]["$slice"]:]
        return found[0] if found else None

    async def insert_one(self, doc):
        self._find({})
        self.docs[doc["_id"]] = copy.deepcopy(doc)

    async def update_one(self, where, change):
        found = self._find(where)
        for d in found:
            push = change["$push"]["turns"]
            d["turns"] = (d["turns"] + copy.deepcopy(push["$each"]))[push["$slice"]:]
            d.update(change["$set"])
        return type("R", (), {"matched_count": len(found)})

    async def delete_one(self, where):
        found = self._find(where)
        for d in found:
            del self.docs[d["_id"]]
        return type("R", (), {"deleted_count": len(found)})

    def find(self, where, projection):
        rows = self._find(where)

        class Cursor:
            def sort(self, key, direction):
                rows.sort(key=lambda d: d[key], reverse=direction < 0)
                return self

            def limit(self, n):
                del rows[n:]
                return self

            async def __aiter__(self):
                for d in rows:
                    yield d
        return Cursor()


@pytest.fixture
def db(monkeypatch):
    col = FakeCollection()
    monkeypatch.setattr(history, "get_db", lambda: {"conversations": col})
    monkeypatch.setattr(history, "_down_until", 0.0)
    monkeypatch.setattr(history, "_indexed", False)
    monkeypatch.setattr(history, "passages", lambda ids, owner: {i: f"text of {i}" for i in ids if i != "gone"})
    return col


def cite(chunk_id="c1", kind="investor", passage="A passage from the book."):
    return {"chunk_id": chunk_id, "book": "Letter", "author": "A", "page": 1, "passage": passage, "score": .9, "kind": kind}


def data(answer="Value matters [1].", persona="buffett", citations=None, **more):
    return {"answer": answer, "persona": persona, "citations": citations or [cite()],
            "contexts": ["A passage from the book."], "queries": ["q"], "question": None, **more}


run = asyncio.run


def test_save_then_open(db):
    async def go():
        cid = await history.save(ME, None, "What is value?", data())
        assert await history.save(ME, cid, "Why?", data("Because [1].")) == cid
        return cid, await history.get(ME, cid), await history.listing(ME)
    cid, chat, chats = run(go())
    assert [t["question"] for t in chat["turns"]] == ["What is value?", "Why?"]
    assert chat["turns"][0]["data"]["citations"][0]["passage"] == "text of c1"
    assert [(c["id"], c["title"]) for c in chats] == [(cid, "What is value?")]
    assert chats[0]["updated_at"].endswith("+00:00")


def test_book_and_upload_text_is_never_stored_but_live_figures_are(db):
    run(history.save(ME, None, "q", data(citations=[
        cite(), cite("live:KO", "market", "P/E: 27"), cite("upload-1", "upload", "My private report.")])))
    stored = json.dumps(list(db.docs.values()), default=str)
    assert "A passage from the book." not in stored and "My private report." not in stored and "P/E: 27" in stored


def test_a_passage_that_left_the_library(db):
    async def go():
        return await history.get(ME, await history.save(ME, None, "q", data(citations=[cite("gone")])))
    assert "no longer in the library" in run(go())["turns"][0]["data"]["citations"][0]["passage"]


def test_other_people_cannot_read_change_or_delete_a_chat(db):
    async def go():
        cid = await history.save(ME, None, "private", data())
        assert await history.get(OTHER, cid) is None
        assert await history.recall(OTHER, cid) == []
        assert await history.listing(OTHER) == []
        assert not await history.delete(OTHER, cid)
        assert await history.save(OTHER, cid, "intruder", data()) != cid      # gets a chat of their own
        assert len((await history.get(ME, cid))["turns"]) == 1
        assert await history.delete(ME, cid) and await history.get(ME, cid) is None
    run(go())


def test_recall_gives_the_last_turns_without_citation_marks(db):
    async def go():
        cid = None
        for i in range(5):
            cid = await history.save(ME, cid, f"q{i}", data(f"Answer {i} [1]."))
        await history.save(ME, cid, "why?", data("x" * 2000, question="Why does value matter?"))
        return await history.recall(ME, cid)
    past = run(go())
    assert [t["question"] for t in past] == ["q3", "q4", "Why does value matter?"]     # as it was understood
    assert "[1]" not in past[0]["answer"] and len(past[2]["answer"]) == history.CONTEXT_CHARS


def test_long_chats_drop_their_oldest_turns(db, monkeypatch):
    monkeypatch.setattr(history, "MAX_TURNS", 2)

    async def go():
        cid = None
        for i in range(4):
            cid = await history.save(ME, cid, f"q{i}", data())
        return await history.get(ME, cid)
    assert [t["question"] for t in run(go())["turns"]] == ["q2", "q3"]


def test_without_a_session_nothing_is_stored(db):
    assert run(history.save(None, None, "q", data())) is None and run(history.recall(None, "x")) == []
    assert db.calls == 0


def test_database_down_is_noticed_once_and_leaks_nothing(db, caplog):
    db.broken = True
    assert run(history.save(ME, None, "q", data())) is None
    before = db.calls
    assert run(history.save(ME, None, "q", data())) is None and run(history.recall(ME, "x")) == []
    assert db.calls == before                      # does not wait for a second timeout
    assert "secret" not in caplog.text


# --------------------------------------------------------------------------- follow-up questions
PAST = [{"question": "Would Buffett buy Coca-Cola?", "answer": "He likes the business.", "persona": "buffett"}]


class Script:
    def __init__(self, understood):
        self.understood, self.calls = understood, []

    async def chat(self, messages, **kw):
        first = messages[0].content
        kind = ("understand" if first.startswith("A user is asking") else "plan" if first.startswith("You plan")
                else "judge" if first.startswith("You check") else "answer")
        self.calls.append((kind, messages))
        if kind == "understand" and isinstance(self.understood, Exception):
            raise self.understood
        return LLMResponse({"understand": self.understood, "plan": "{}", "judge": "1 Y",
                            "answer": "Value matters [S1]."}[kind], "fake")


@pytest.fixture
def ask(monkeypatch):
    searched = []
    hit = {"chunk_id": "c1", "book": "Letter", "author": "A", "page": 1, "persona_tag": "marks", "type": "text",
           "scope": "global", "passage": "Value matters.", "score": .9}

    def fake_search(q, *, k=5, persona_tag=None, owner=None):
        searched.append(q)
        return [] if persona_tag == rag.REFERENCE_TAG else [hit]
    monkeypatch.setattr(rag, "search", fake_search)
    monkeypatch.setattr(agent, "documents", lambda owner: [])
    monkeypatch.setattr(personas, "indexed_books", lambda: {"buffett": ["Letter"], "marks": ["Memo"]})
    monkeypatch.setattr("app.services.routing.search", fake_search)
    monkeypatch.setattr("app.services.routing.get_embedder", lambda: lambda texts: [[1.0, 0.0] for _ in texts])
    monkeypatch.setattr("app.services.routing._topic_cache", {})

    def _ask(query, understood, past=PAST, persona="auto"):
        script = Script(understood)
        monkeypatch.setattr(agent, "get_llm_client", lambda: script)

        async def go():
            async for e in agent.stream(query, persona, None, past):
                if e["type"] == "result":
                    return e["data"]
        result = run(go())
        _ask.prompts = {k: m[0].content for k, m in script.calls}
        return result, searched, [k for k, _ in script.calls]
    return _ask


FULL = '{"follow_up": true, "question": "Would it make sense to buy Apple?"}'


def test_follow_up_is_completed_and_stays_with_the_investor(ask):
    r, searched, _ = ask("what about Apple?", FULL)
    assert r["question"] == "Would it make sense to buy Apple?" in searched and "what about Apple?" not in searched
    assert (r["persona"], r["routed_by"]) == ("buffett", "conversation")
    assert r["trace"][0]["step"] == "understand"


def test_a_document_answer_is_not_taken_for_the_investors(ask):
    """The profit in a user's report was once asked about as "Ray Dalio's profit"."""
    past = [{"question": "How much debt is in my document?", "answer": "62 crore.", "persona": "dalio", "from_document": True}]
    full = '{"follow_up": true, "question": "What is second-level thinking?"}'
    r = ask("and its profit?", full, past=past)[0]
    said = ask.prompts["understand"]
    assert "The user's own document, summarised: 62 crore." in said and "Dalio" not in said
    assert r["routed_by"] != "conversation"


def test_follow_up_can_switch_investor(ask):
    named = '{"follow_up": true, "question": "Would Howard Marks buy Coca-Cola?"}'
    assert ask("and Marks?", named)[0]["persona"] == "marks"
    assert ask("what about Apple?", FULL, persona="marks")[0]["routed_by"] == "user"


@pytest.mark.parametrize("reply", ['{"follow_up": false, "question": "x"}', "not json", '{"follow_up": true, "question": ""}',
                                   '{"follow_up": true}', "[]", RuntimeError("down")])
def test_otherwise_the_message_is_used_as_typed(ask, reply):
    r, searched, _ = ask("What is second-level thinking, says Marks?", reply)
    assert r["question"] is None and "What is second-level thinking, says Marks?" in searched
    assert r["persona"] == "marks"


def test_first_question_costs_no_extra_call(ask):
    assert "understand" not in ask("What is value, Buffett?", FULL, past=[])[2]


# --------------------------------------------------------------------------- HTTP
def test_http_conversation(db, ask, monkeypatch):
    ask("warm up", FULL)                            # installs the scripted model
    client, head = TestClient(app), {"X-Session-Id": ME}
    body = {"query": "What is value, Buffett?", "session_id": ME}
    first = client.post("/api/v1/chat", json=body).json()["data"]
    cid = first["conversation_id"]
    again = client.post("/api/v1/chat", json={**body, "query": "what about Apple?", "conversation_id": cid}).json()["data"]
    assert again["conversation_id"] == cid and again["question"]

    url = "/api/v1/conversations"
    assert [c["id"] for c in client.get(url, headers=head).json()["data"]] == [cid]
    assert len(client.get(f"{url}/{cid}", headers=head).json()["data"]["turns"]) == 2
    stranger = client.get(f"{url}/{cid}", headers={"X-Session-Id": OTHER})
    assert stranger.status_code == 404 and stranger.json()["error"]["code"] == "NOT_FOUND"
    assert client.get(url).status_code == 422
    assert client.delete(f"{url}/{cid}", headers=head).json()["success"]
    assert client.delete(f"{url}/{cid}", headers=head).status_code == 404

    db.broken = True
    down = client.get(url, headers=head)
    assert down.status_code == 503 and down.json()["error"]["code"] == "HISTORY_UNAVAILABLE"
    answered = client.post("/api/v1/chat", json=body)
    assert answered.status_code == 200 and answered.json()["data"]["conversation_id"] is None
