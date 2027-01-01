from fastapi import APIRouter

from app.schemas import ok
from app.services.checklist import CRITERIA
from app.services.personas import PERSONAS
from app.services.retrieval import indexed_books

router = APIRouter(tags=["personas"])


@router.get("/personas")
def list_personas():
    """Every investor; `available` is false until their texts are indexed."""
    books = indexed_books()
    return ok([
        {
            "id": p.id,
            "name": p.name,
            "philosophy": p.philosophy,
            "source_books": books.get(p.persona_tag, []),
            "available": bool(books.get(p.persona_tag)),
            "has_checklist": p.id in CRITERIA,
        }
        for p in PERSONAS.values()
    ])
