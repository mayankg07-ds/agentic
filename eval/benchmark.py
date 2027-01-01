"""Three systems, the same questions: the model alone, plain RAG, and the research agent.

    python eval/benchmark.py run               # answer everything (resumable, uses the LLM)
    python eval/benchmark.py run --seconds 90  # start no new answers after 90 s; run again to continue
    python eval/benchmark.py report            # print the table, save eval/results/checkpoint6.json

Answers go to eval/runs/answers.json, which is not committed because it holds passages from
the books. The investor is given, so this compares answers and not routing.

"Supported" here comes from our own judge, which the agent also uses to improve its answers, so
it favours the agent. eval/ragas_score.py adds a grade from RAGAS with a different model.
"""

import argparse
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SYSTEMS = ("llm", "rag", "agent")
ANSWERS = ROOT / "eval" / "runs" / "answers.json"
RAGAS = ROOT / "eval" / "runs" / "ragas.json"
PARALLEL = 3


def questions() -> list[dict]:
    out = []
    for name in ("questions.json", "questions_plain.json", "questions_books.json", "questions_benchmark.json"):
        out += json.loads((ROOT / "eval" / name).read_text(encoding="utf-8"))["questions"]
    return out


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


async def run(seconds: float) -> None:
    from app.core.llm import ChatMessage, get_llm_client
    from app.services import agent, faithfulness, rag
    from app.services.personas import get_persona
    from app.services.routing import route

    llm, start, done = get_llm_client(), time.time(), load(ANSWERS)
    limit = asyncio.Semaphore(PARALLEL)
    ANSWERS.parent.mkdir(exist_ok=True)

    async def alone(q: str, p) -> dict:
        system = (f"You explain the investing views of {p.name}. {p.voice} Be concise: a short direct answer "
                  f"first, then supporting detail. If you do not know, reply with {rag.REFUSAL_TAG} and one "
                  "sentence. Never tell the reader to buy or sell.")
        r = await llm.chat([ChatMessage("system", system), ChatMessage("user", q)],
                           max_tokens=rag.ANSWER_MAX_TOKENS, temperature=0.2, thinking=False)
        text = rag.strip_think(r.text)
        return {"answer": text.replace(rag.REFUSAL_TAG, "").strip(), "citations": [], "warnings": [],
                "refused": text.lstrip("*_ ").startswith(rag.REFUSAL_TAG), "contexts": []}

    async def one(item: dict) -> None:
        async with limit:
            if item["id"] in done or time.time() - start > seconds:
                return
            q = item["q"]
            pid = item["persona"] or (await asyncio.to_thread(route, q)).persona.id
            p, row = get_persona(pid), {}
            try:
                row["agent"] = await agent.run(q, pid)
                row["rag"] = await rag.answer(q, p)
                row["llm"] = await alone(q, p)
                for name in ("rag", "llm"):
                    r = row[name]
                    # The model alone has no sources, so it is held against what the agent found.
                    hits = [{"book": "Source", "author": "", "passage": c}
                            for c in (r["contexts"] or row["agent"]["contexts"])]
                    v = None if r["refused"] else await faithfulness.judge(r["answer"], hits, llm)
                    r["faithfulness"] = v["score"] if v else None
            except Exception as e:
                print(f"{item['id']}: {type(e).__name__}: {str(e)[:150]} (will retry next run)", flush=True)
                return
            keep = ("answer", "refused", "faithfulness", "warnings", "contexts")
            done[item["id"]] = {"q": q, **{s: {**{k: row[s][k] for k in keep},
                                               "cited": [c["chunk_id"] for c in row[s]["citations"]]} for s in SYSTEMS}}
            ANSWERS.write_text(json.dumps(done, indent=1), encoding="utf-8")
            print(item["id"], {s: "refused" if row[s]["refused"] else row[s]["faithfulness"] for s in SYSTEMS}, flush=True)

    items = questions()
    await asyncio.gather(*(one(i) for i in items))
    print(f"{len(done)}/{len(items)} answered")


def report() -> None:
    done, graded = load(ANSWERS), load(RAGAS)
    items = [i for i in questions() if i["id"] in done]
    out = {"questions": len(items), "systems": {}}
    for s in SYSTEMS:
        rows = [(i, done[i["id"]][s]) for i in items]
        ask = [(i, r) for i, r in rows if not i.get("refuse")]
        trap = [r for i, r in rows if i.get("refuse")]
        with_docs = [(i, r) for i, r in ask if i.get("docs")]

        def mean(xs):
            xs = [x for x in xs if x is not None]
            return round(statistics.mean(xs), 3) if xs else None

        out["systems"][s] = {
            "supported_own_judge": mean(r["faithfulness"] for _, r in ask),
            **{f"ragas_{m}": mean(graded.get(f"{i['id']}/{s}", {}).get(m) for i, _ in ask)
               for m in ("faithfulness", "answer_relevancy")},
            "answers_fully_supported": [sum(r["faithfulness"] == 1 for _, r in ask), len(ask)],
            "cites_expected_document": [sum(any(c.rsplit("-p", 1)[0] in i["docs"] for c in r["cited"])
                                            for i, r in with_docs), len(with_docs)],
            "refused_when_it_should": [sum(r["refused"] for r in trap), len(trap)],
            "refused_when_it_should_not": [sum(r["refused"] for _, r in ask), len(ask)],
            "answers_with_warnings": [sum(bool(r["warnings"]) for _, r in ask), len(ask)],
        }
    print(f"{'':<28}" + "".join(f"{s:>12}" for s in SYSTEMS))
    for k in out["systems"]["llm"]:
        cells = [out["systems"][s][k] for s in SYSTEMS]
        print(f"{k:<28}" + "".join(f"{(f'{c[0]}/{c[1]}' if isinstance(c, list) else '-' if c is None else c):>12}" for c in cells))
    (ROOT / "eval" / "results" / "checkpoint6.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["run", "report"])
    ap.add_argument("--seconds", type=float, default=1e9)
    args = ap.parse_args()
    asyncio.run(run(args.seconds)) if args.what == "run" else report()
