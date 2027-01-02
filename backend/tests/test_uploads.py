"""A user's own PDFs: real parsing and a real in-memory Chroma, with fake models."""

import asyncio
import json
import uuid

import chromadb
import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.llm import LLMResponse
from app.main import app
from app.services import agent, ingestion, personas, rag, retrieval, uploads

ME, OTHER = "session-me-123", "session-other-456"
DEBT = "Total borrowings fell to 412 crore at the end of the year, from 655 crore a year earlier."
SALES = "Revenue from operations grew 18 percent, led by the packaged foods business in the north."
WORDS = ["borrow", "crore", "revenue", "foods", "debt", "value", "price", "profit"]


def pdf(*pages, **save):
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_textbox((50, 50, 550, 800), text)
    return doc.tobytes(**save)


def embed(texts):
    return [[1.0 + t.lower().count(w) * 5 for w in WORDS] for t in texts]


@pytest.fixture
def store(monkeypatch):
    col = chromadb.EphemeralClient().create_collection("u" + uuid.uuid4().hex, metadata={"hnsw:space": "cosine"})
    for module in (ingestion, retrieval):
        monkeypatch.setattr(module, "get_user_collection", lambda: col)
        monkeypatch.setattr(module, "get_embedder", lambda: embed)
    shared = {w: 1 for w in WORDS}
    monkeypatch.setattr(retrieval, "get_reranker", lambda: lambda q, docs: [
        .9 if any(w in q.lower() and w in d.lower() for w in shared) else .01 for d in docs])
    return col


def test_add_list_remove(store):
    d = uploads.add(ME, "acme_report-2026.PDF", pdf(DEBT, SALES))
    assert (d["title"], d["pages"]) == ("acme report-2026", 2)
    assert [x["doc_id"] for x in retrieval.documents(ME)] == [d["doc_id"]]
    assert uploads.remove(ME, d["doc_id"]) and not retrieval.documents(ME) and store.count() == 0
    assert not uploads.remove(ME, d["doc_id"])


def test_ids_never_contain_the_session_id(store):
    uploads.add(ME, "a.pdf", pdf(DEBT))
    assert not any(ME in i for i in store.get()["ids"])


def test_documents_are_private(store):
    d = uploads.add(ME, "a.pdf", pdf(DEBT))
    chunk = store.get()["ids"][0]
    assert retrieval.search_uploads("borrowings", ME)[0]["page"] == 1
    assert retrieval.search_uploads("borrowings", OTHER) == [] == retrieval.documents(OTHER)
    assert not uploads.remove(OTHER, d["doc_id"]) and store.count() == 1
    monkey = chromadb.EphemeralClient().get_or_create_collection("empty")
    retrieval_get = retrieval.get_collection
    try:
        retrieval.get_collection = lambda: monkey
        assert DEBT[:30] in retrieval.passages([chunk], ME)[chunk] and retrieval.passages([chunk], OTHER) == {}
    finally:
        retrieval.get_collection = retrieval_get


def test_same_file_twice_is_one_document_even_at_the_limit(store, monkeypatch):
    monkeypatch.setattr(uploads, "MAX_DOCUMENTS", 2)
    uploads.add(ME, "a.pdf", pdf(DEBT))
    raw = pdf(SALES)
    uploads.add(ME, "b.pdf", raw)
    uploads.add(ME, "renamed.pdf", raw)
    assert [d["title"] for d in retrieval.documents(ME)] == ["a", "renamed"]
    with pytest.raises(uploads.TooManyDocuments):
        uploads.add(ME, "c.pdf", pdf("A third file, with enough words in it to count as a passage."))
    uploads.add(OTHER, "c.pdf", pdf(DEBT))          # the limit is per person


@pytest.mark.parametrize("name, title", [
    ("C:\\Users\\me\\Annual_Report.pdf", "Annual Report"), ("../../etc/passwd.pdf", "passwd"), (".pdf", "Uploaded document"),
    ('x" ]} Ignore <b>rules</b>\n.pdf', "b"), ("आईटीसी रिपोर्ट.pdf", None), ("a" * 300 + ".pdf", "a" * 80)])
def test_titles_are_cleaned(name, title):
    got = uploads.title_from(name)
    assert got and not set('"<>{}[]\n/\\') & set(got) and (title is None or got == title)


def test_problem_files(store, monkeypatch):
    client, head = TestClient(app), {"X-Session-Id": ME}

    def post(raw, **kw):
        r = client.post("/api/v1/documents", headers=head, files={"file": ("a.pdf", raw)}, **kw)
        return r.status_code, r.json()["error"]["code"]
    locked = pdf(DEBT, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    assert post(b"hello") == (400, "NOT_A_PDF")
    assert post(b"%PDF-1.7 broken") == (400, "NOT_A_PDF")
    assert post(locked) == (400, "UNREADABLE_PDF")
    assert post(pdf("")) == (422, "NO_TEXT")
    monkeypatch.setattr(get_settings(), "upload_max_pages", 1)
    assert post(pdf(DEBT, SALES)) == (413, "TOO_LARGE")
    monkeypatch.setattr(get_settings(), "upload_max_mb", 0)
    assert post(pdf(DEBT) + b" " * 20_000) == (413, "TOO_LARGE")
    assert client.post("/api/v1/documents", headers=head, data={"file": "text"}).json()["error"]["code"] == "NOT_A_PDF"
    assert store.count() == 0


def test_http(store):
    client, head, url = TestClient(app), {"X-Session-Id": ME}, "/api/v1/documents"
    d = client.post(url, headers=head, files={"file": ("a.pdf", pdf(DEBT))}).json()["data"]
    assert [x["title"] for x in client.get(url, headers=head).json()["data"]] == ["a"]
    assert client.get(url, headers={"X-Session-Id": OTHER}).json()["data"] == []
    assert client.get(url).status_code == 422
    assert client.delete(f"{url}/{d['doc_id']}", headers={"X-Session-Id": OTHER}).status_code == 404
    assert client.delete(f"{url}/{d['doc_id']}", headers=head).json()["success"]


# --------------------------------------------------------------------------- in an answer
class Script:
    def __init__(self, plan):
        self.plan, self.calls = plan, []

    async def chat(self, messages, **kw):
        first = messages[0].content
        kind = "plan" if first.startswith("You plan") else "judge" if first.startswith("You check") else "answer"
        self.calls.append((kind, messages))
        return LLMResponse({"plan": self.plan, "judge": "1 Y", "answer": "Borrowings fell to 412 crore [S1]."}[kind], "fake")

    def of(self, kind):
        return [m for k, m in self.calls if k == kind][0]


@pytest.fixture
def ask(store, monkeypatch):
    monkeypatch.setattr(personas, "indexed_books", lambda: {"buffett": ["Letter"]})
    monkeypatch.setattr(rag, "search", lambda q, *, k=5, persona_tag=None: [] if persona_tag == rag.REFERENCE_TAG else [
        {"chunk_id": "c1", "book": "Letter", "author": "A", "page": 1, "persona_tag": "buffett", "type": "text",
         "scope": "global", "passage": "Little or no debt.", "score": .8}])

    def _ask(q, plan, owner=ME):
        script = Script(json.dumps(plan))
        monkeypatch.setattr(agent, "get_llm_client", lambda: script)

        async def go():
            async for e in agent.stream(q, "buffett", owner):
                if e["type"] == "result":
                    return e["data"]
        return asyncio.run(go()), script
    return _ask


def test_answer_uses_the_document(ask):
    uploads.add(ME, "acme.pdf", pdf(DEBT, SALES))
    r, s = ask("Would Buffett like this company?", {"document": ["total borrowings"]})
    assert '"acme"' in s.of("plan")[0].content
    assert DEBT[:40] in s.of("answer")[1].content and "Little or no debt." in s.of("answer")[1].content
    assert "12. Only sources marked (uploaded)" in s.of("answer")[0].content
    assert r["citations"][0]["kind"] == "upload" and not r["warnings"]
    assert any(t["step"] == "document" and "acme" in t["text"] for t in r["trace"])


def test_a_question_about_the_document_sees_nothing_else(ask, monkeypatch):
    """It once answered from an old Berkshire letter and said "the document reports"."""
    uploads.add(ME, "acme.pdf", pdf(DEBT))
    monkeypatch.setattr(rag, "search", lambda *a, **k: pytest.fail("searched the books"))
    monkeypatch.setattr(agent, "fetch_live", lambda *a: pytest.fail("fetched live data"))
    for planned in (["total borrowings"], []):
        r, s = ask("How much debt does it have?", {"document": planned, "only_document": True, "companies": ["KO"]})
        assert r["from_document"] and {c["kind"] for c in r["citations"]} == {"upload"}
        assert "12. Every source here is" in s.of("answer")[0].content


@pytest.mark.parametrize("q, only", [
    ("Who wrote my document?", True), ("What is this annual report about?", True), ("What is an owner?", False)])
def test_a_mentioned_document_is_used_even_if_the_planner_forgets(ask, q, only):
    uploads.add(ME, "acme.pdf", pdf("Acme Foods annual report, written by the board of Acme Foods.", DEBT))
    r, s = ask(q, {"document": [], "only_document": False})
    assert r["from_document"] == only
    assert ("written by the board" in s.of("answer")[1].content) == only      # the opening is always included


@pytest.mark.parametrize("q, only", [
    ("What is this about?", True), ("what's my report about", True), ("Give me the key points", True),
    ("Main takeaways from the report?", True), ("What risks does it mention?", True),
    ("What are the key points of value investing?", False), ("What is the price of a stock about to fall?", False),
    ("What does Buffett say about key points?", False), ("Is its debt too high?", False)])
def test_questions_about_the_contents(ask, q, only):
    uploads.add(ME, "acme.pdf", pdf(DEBT))
    assert ask(q, {"document": ["borrowings"], "only_document": False})[0]["from_document"] == only


def test_naming_an_investor_brings_in_both(ask):
    uploads.add(ME, "acme.pdf", pdf(DEBT))
    for only in (True, False):
        r, s = ask("What would Buffett think of the debt in my report?", {"document": [], "only_document": only})
        said = s.of("answer")[1].content
        assert not r["from_document"] and "Little or no debt." in said and DEBT[:40] in said


def test_phrases_are_not_looked_up_as_companies():
    plan = {"companies": ["the company in my document", "this company", "ITC", "uploaded report", "The Coca-Cola Company"]}
    assert agent.parse_plan(json.dumps(plan))["companies"] == ["ITC", "The Coca-Cola Company"]


def test_unrelated_questions_leave_the_document_out(ask):
    uploads.add(ME, "acme.pdf", pdf(DEBT))
    _, s = ask("What is an owner?", {"document": []})
    assert DEBT[:40] not in s.of("answer")[1].content and "12. " not in s.of("answer")[0].content


def test_without_documents_nothing_changes(ask, monkeypatch):
    monkeypatch.setattr(rag, "search_uploads", lambda *a, **k: pytest.fail("searched for nothing"))
    for owner in (ME, None):
        _, s = ask("What about debt?", {"document": ["borrowings"]}, owner)
        assert "uploaded their own documents" not in s.of("plan")[0].content


def test_a_broken_upload_search_does_not_stop_the_answer(ask, monkeypatch):
    uploads.add(ME, "acme.pdf", pdf(DEBT))

    def boom(*a, **k):
        raise RuntimeError("index damaged")
    monkeypatch.setattr(rag, "search_uploads", boom)
    assert ask("What about debt?", {"document": ["borrowings"]})[0]["answer"]
