"""Pick the investor who should answer.

  1. an explicit choice always wins
  2. "auto" + an investor (or their firm) named in the question -> that investor
  3. "auto" otherwise -> two signals added together, both local (no LLM call):
       topic     how close the question is to each investor's typical questions
       evidence  how well each investor's best passage answers it, which catches
                 terms they coined ("institutional imperative", "risk parity")
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Optional

from app.services.ingestion import Embedder, get_embedder
from app.services.personas import (
    DEFAULT_PERSONA, PERSONAS, Persona, available_personas, get_persona,
)
from app.services.retrieval import search

TOP_TOPICS = 2      # average the best N topic matches, so one lucky match can't decide
EVIDENCE_WEIGHT = 0.1      # higher favours whoever has the most text: big books often hold one lucky passage
EVIDENCE_PASSAGES = 20


@dataclass(frozen=True)
class Route:
    persona: Persona
    routed_by: str        # "user" | "name" | "topic" | "default"


_topic_cache: dict[str, list[list[float]]] = {}


def _topic_vectors(p: Persona, embed: Embedder) -> list[list[float]]:
    if p.id not in _topic_cache:
        _topic_cache[p.id] = embed(list(p.topics))
    return _topic_cache[p.id]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = (sum(x * x for x in a) * sum(y * y for y in b)) ** 0.5
    return dot / norm if norm else 0.0


def named_in(query: str) -> Optional[Persona]:
    """The investor mentioned first in the question, available or not."""
    found = [(m.start(), p.id) for p in PERSONAS.values() if (m := re.search(p.aliases, query))]
    return PERSONAS[min(found)[1]] if found else None


def route(query: str, requested: str = "auto", *, embedder: Optional[Embedder] = None,
          search_fn: Optional[Callable] = None) -> Route:
    requested = (requested or "auto").strip().lower()
    if requested != "auto":
        return Route(get_persona(requested), "user")

    named = named_in(query)
    if named:             # raises if their texts are missing: better than a stand-in answer
        return Route(get_persona(named.id), "name")

    candidates = available_personas()
    if not candidates:
        return Route(get_persona(DEFAULT_PERSONA), "default")
    embed = embedder or get_embedder()
    qv = embed([query])[0]
    evidence: dict[str, float] = {}
    for h in (search_fn or search)(query, k=EVIDENCE_PASSAGES):
        evidence[h["persona_tag"]] = max(evidence.get(h["persona_tag"], 0.0), h["score"])

    def score(p: Persona) -> float:
        sims = sorted((_cosine(qv, v) for v in _topic_vectors(p, embed)), reverse=True)
        topic = sum(sims[:TOP_TOPICS]) / len(sims[:TOP_TOPICS])
        return topic + EVIDENCE_WEIGHT * evidence.get(p.persona_tag, 0.0)

    return Route(max(candidates, key=score), "topic")
