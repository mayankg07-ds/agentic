"""How often is the faithfulness judge right? (uses the LLM, under a minute)

    python eval/judge_check.py            # 3 runs, to see whether it is also consistent
    python eval/judge_check.py --runs 1

Missed:       unsupported sentences the judge let through (the dangerous kind of error)
False alarm:  supported sentences it rejected
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.core.llm import get_llm_client  # noqa: E402
from app.core.vectorstore import get_collection  # noqa: E402
from app.services import faithfulness, market  # noqa: E402

ITC = {
    "symbol": "ITC.NS", "name": "ITC Limited", "currency": "INR", "price": 296.6, "pe": 19.68,
    "forward_pe": 18.02, "earnings_yield_pct": 5.1, "peg": 3.62, "price_to_book": 5.22,
    "market_cap": 3717278728192, "return_on_equity_pct": 26.8, "profit_margin_pct": 24.4,
    "earnings_growth_pct": -18.8, "revenue_growth_pct": 3.9, "debt_to_equity_pct": 0.68,
    "free_cash_flow": 152173494272, "dividend_yield_pct": 5.4, "week52_low": 252.8,
    "week52_high": 402.7, "financial_currency": "INR", "as_of": "2027-01-01 10:00 UTC",
    "source": "Yahoo Finance",
}


def source(chunk: str) -> dict:
    if chunk == "ITC":
        return market.quote_source(ITC)
    got = get_collection().get(ids=[chunk], include=["documents", "metadatas"])
    if not got["ids"]:
        raise SystemExit(f"{chunk} is not in the index; run ingestion first")
    return {**got["metadatas"][0], "passage": got["documents"][0]}


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    runs = ap.parse_args().runs
    cases = json.loads((ROOT / "eval" / "judge_cases.json").read_text(encoding="utf-8"))["cases"]
    llm, hits = get_llm_client(), [source(c["chunk"]) for c in cases]
    for c in cases:      # the splitter must keep each sentence whole, or labels shift
        texts = [s for _, s in c["sentences"]]
        assert faithfulness.split_sentences("\n".join(texts)) == texts, c["chunk"]

    limit = asyncio.Semaphore(4)

    async def one(case, hit):
        async with limit:
            return await faithfulness.judge("\n".join(s for _, s in case["sentences"]), [hit], llm)

    jobs = [(c, h) for _ in range(runs) for c, h in zip(cases, hits)]
    results = await asyncio.gather(*(one(c, h) for c, h in jobs))
    tally = {"missed": [0, 0], "false_alarm": [0, 0]}
    wrong: dict[str, int] = {}
    for (case, _), r in zip(jobs, results):
        if r is None:
            print("judge failed on", case["chunk"])
            continue
        flagged = {u["text"] for u in r["unsupported"]}
        for label, s in case["sentences"]:
            key = "missed" if label == "N" else "false_alarm"
            bad = (s not in flagged) if label == "N" else (s in flagged)
            tally[key][0] += bad
            tally[key][1] += 1
            if bad:
                wrong[f"{key:<12} {s}"] = wrong.get(f"{key:<12} {s}", 0) + 1
    for k, n in sorted(wrong.items()):
        print(f"  {n}/{runs}  {k}")
    for k, (a, b) in tally.items():
        print(f"{k:<12} {a}/{b}  ({a / max(b, 1):.0%})")


if __name__ == "__main__":
    asyncio.run(main())
