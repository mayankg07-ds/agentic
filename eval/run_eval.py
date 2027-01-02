"""Score persona routing and retrieval on eval/questions.json (no LLM, ~1 minute).

    python eval/run_eval.py                 # print the scores
    python eval/run_eval.py --save after    # also write eval/results/after.json
    python eval/run_eval.py --plain         # everyday wording that avoids the books' terms
    python eval/run_eval.py --books         # Lynch's books and Big Debt Crises
    python eval/run_eval.py --holdout       # routing on questions never used for tuning

Routing:   did "auto" pick the expected investor?
Doc hit:   is an expected document among the passages given to the model?
Page hit:  same, and on an expected page (questions that list pages only).
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.services import rag  # noqa: E402
from app.services.personas import PersonaUnavailable, get_persona  # noqa: E402
from app.services.routing import route  # noqa: E402


def pick(q: str) -> str:
    try:
        return route(q).persona.id
    except PersonaUnavailable:
        return "unavailable"


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", metavar="NAME")
    ap.add_argument("--holdout", action="store_true")
    ap.add_argument("--plain", action="store_true")
    ap.add_argument("--books", action="store_true")
    args = ap.parse_args()
    name = ("routing_holdout.json" if args.holdout else
            "questions_plain.json" if args.plain else
            "questions_books.json" if args.books else "questions.json")
    data = json.loads((ROOT / "eval" / name).read_text(encoding="utf-8"))

    rows, routes = [], []
    for item in data.get("questions", []):
        got = pick(item["q"])
        if item["persona"]:
            routes.append((item["q"], item["persona"], got))
        if item.get("refuse"):
            continue
        hits = await rag._retrieve([item["q"]], get_persona(got), None, rag.search)
        found = [(h["chunk_id"].rsplit("-p", 1)[0], h["page"]) for h in hits]
        docs = [f for f in found if f[0] in item["docs"]]
        pages = item.get("pages")          # a list, or one list per document
        page = any(p in (pages.get(d, []) if isinstance(pages, dict) else pages) for d, p in docs) if pages else None
        rows.append({"id": item["id"], "routed": got, "doc_hit": bool(docs), "page_hit": page})
    routes += [(i["q"], i["persona"], pick(i["q"])) for i in data.get("routing_only", [])]

    paged = [r for r in rows if r["page_hit"] is not None]
    scores = {
        "routing": [sum(e == g for _, e, g in routes), len(routes)],
        "doc_hit": [sum(r["doc_hit"] for r in rows), len(rows)],
        "page_hit": [sum(r["page_hit"] for r in paged), len(paged)],
    }
    for r in rows:
        if not r["doc_hit"] or r["page_hit"] is False:
            print("  miss ", r)
    for q, e, g in routes:
        if e != g:
            print(f"  route  wanted {e:<8} got {g:<8} {q}")
    scores = {k: v for k, v in scores.items() if v[1]}
    for k, (a, b) in scores.items():
        print(f"{k:<9} {a}/{b}  ({a / b:.0%})")
    if args.save:
        out = ROOT / "eval" / "results" / f"{args.save}.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps({"scores": scores, "rows": rows}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
