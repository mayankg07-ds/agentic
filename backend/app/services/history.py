"""Chat history in MongoDB: one document per conversation.

There are no accounts. Conversations belong to the anonymous id kept in the user's browser, and
every query filters on it.

Passages are not stored: citations keep the chunk id, and the text is looked up again when a
conversation is opened. So the books stay on this machine, and deleting an uploaded document
removes its passages from past chats too. Live figures are stored, since they can't be looked up.

Chat must work without MongoDB, so `recall` and `save` never raise. After a failure they give up
at once for a minute instead of making every question wait for a timeout.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from app.core.db import get_db
from app.services import faithfulness
from app.services.retrieval import passages

log = logging.getLogger(__name__)

MAX_TURNS = 50            # per conversation; the oldest go first
LIST_LIMIT = 50
CONTEXT_TURNS = 3         # how far back a follow-up question can refer
CONTEXT_CHARS = 700
TITLE_CHARS = 80
RETRY_AFTER = 60
NOT_STORED = ("contexts", "queries")

_down_until = 0.0
_indexed = False


class HistoryUnavailable(RuntimeError):
    pass


async def _col():
    global _indexed
    col = get_db()["conversations"]
    if not _indexed:
        await col.create_index([("owner", 1), ("updated_at", -1)])
        _indexed = True
    return col


def _failed(what: str, e: Exception) -> None:
    global _down_until
    _down_until = time.monotonic() + RETRY_AFTER
    log.warning("chat history: %s failed (%s)", what, type(e).__name__)     # the message can hold the address


# --------------------------------------------------------------------------- used while chatting
async def recall(owner: Optional[str], conversation_id: Optional[str]) -> list[dict]:
    """The last few turns as {"question", "answer", "persona", "from_document"}, oldest first. Empty if there are none."""
    if not owner or not conversation_id or time.monotonic() < _down_until:
        return []
    try:
        doc = await (await _col()).find_one({"_id": conversation_id, "owner": owner},
                                            {"turns": {"$slice": -CONTEXT_TURNS}})
    except Exception as e:
        _failed("reading", e)
        return []
    return [{"question": t["data"].get("question") or t["question"], "persona": t["data"]["persona"],
             "from_document": bool(t["data"].get("from_document")),
             "answer": faithfulness.plain(t["data"]["answer"])[:CONTEXT_CHARS]}
            for t in (doc or {}).get("turns", [])]


def _slim(data: dict) -> dict:
    return {**{k: v for k, v in data.items() if k not in NOT_STORED},
            "citations": [c if c["kind"] == "market" else {**c, "passage": None}
                          for c in data["citations"]]}


async def save(owner: Optional[str], conversation_id: Optional[str], question: str, data: dict) -> Optional[str]:
    """Adds a turn and returns the conversation's id, or None if it could not be saved.
    An unknown id (for example, deleted in another tab) starts a new conversation."""
    if not owner or time.monotonic() < _down_until:
        return None
    now = datetime.now(timezone.utc)
    turn = {"question": question, "data": _slim(data), "at": now}
    try:
        col = await _col()
        if conversation_id:
            done = await col.update_one(
                {"_id": conversation_id, "owner": owner},
                {"$push": {"turns": {"$each": [turn], "$slice": -MAX_TURNS}}, "$set": {"updated_at": now}})
            if done.matched_count:
                return conversation_id
        new = str(uuid.uuid4())
        await col.insert_one({"_id": new, "owner": owner, "title": question[:TITLE_CHARS],
                              "created_at": now, "updated_at": now, "turns": [turn]})
        return new
    except Exception as e:
        _failed("saving", e)
        return None


# --------------------------------------------------------------------------- past conversations
async def _try(what: str, work) -> Any:
    try:
        return await work(await _col())
    except Exception as e:
        _failed(what, e)
        raise HistoryUnavailable("Past chats can't be reached right now.") from e


async def listing(owner: str) -> list[dict]:
    async def work(col):
        cursor = col.find({"owner": owner}, {"title": 1, "updated_at": 1}).sort("updated_at", -1).limit(LIST_LIMIT)
        return [{"id": d["_id"], "title": d["title"], "updated_at": _iso(d["updated_at"])} async for d in cursor]
    return await _try("listing", work)


async def get(owner: str, conversation_id: str) -> Optional[dict]:
    """The whole conversation with its passages back in place. None if it isn't this owner's."""
    doc = await _try("opening", lambda col: col.find_one({"_id": conversation_id, "owner": owner}))
    if doc is None:
        return None
    cites = [c for t in doc["turns"] for c in t["data"]["citations"] if c["passage"] is None]
    found = await asyncio.to_thread(passages, [c["chunk_id"] for c in cites], owner)
    for c in cites:
        c["passage"] = found.get(c["chunk_id"]) or "This passage is no longer in the library."
    return {"id": doc["_id"], "title": doc["title"],
            "turns": [{"question": t["question"], "data": t["data"]} for t in doc["turns"]]}


async def delete(owner: str, conversation_id: str) -> bool:
    done = await _try("deleting", lambda col: col.delete_one({"_id": conversation_id, "owner": owner}))
    return done.deleted_count > 0


def _iso(d: datetime) -> str:
    return d.replace(tzinfo=timezone.utc).isoformat()         # MongoDB returns UTC without saying so
