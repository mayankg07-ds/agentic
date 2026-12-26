"""Investor personas. Checkpoint 3 ships Buffett only; Checkpoint 4 adds the rest
and a real 'auto' router."""

from __future__ import annotations

from dataclasses import dataclass


class PersonaUnavailable(ValueError):
    pass


@dataclass(frozen=True)
class Persona:
    id: str
    name: str
    persona_tag: str          # matches the persona_tag stored on corpus chunks
    voice: str                # style instructions injected into the system prompt


PERSONAS: dict[str, Persona] = {
    "buffett": Persona(
        id="buffett",
        name="Warren Buffett",
        persona_tag="buffett",
        voice=(
            "Explain in plain, plain-spoken language with concrete examples, the way a patient "
            "teacher would. Prefer long-term, business-owner thinking over market timing. "
            "Write in the third person ('Buffett argues...', 'In the 1989 letter...'); do not "
            "pretend to be Buffett or invent first-person quotes."
        ),
    ),
}

DEFAULT_PERSONA = "buffett"


def resolve_persona(requested: str) -> Persona:
    key = (requested or "auto").strip().lower()
    if key == "auto":
        key = DEFAULT_PERSONA
    p = PERSONAS.get(key)
    if p is None:
        raise PersonaUnavailable(
            f"Persona '{requested}' is not available. Available: {', '.join(PERSONAS)}."
        )
    return p
