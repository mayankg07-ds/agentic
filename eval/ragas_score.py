"""Grade the saved benchmark answers with RAGAS, using a different model as the judge.

    eval/.venv/Scripts/python.exe eval/ragas_score.py                # resumable
    eval/.venv/Scripts/python.exe eval/ragas_score.py --seconds 60   # a batch at a time

Needs eval/requirements.txt (its own environment) and eval/runs/answers.json from
benchmark.py. `python eval/benchmark.py report` then includes these scores.

The judge is from another company than the model that writes the answers, so it doesn't share
its blind spots. Refusals are skipped: they make no claims, and the report counts them separately.
"""

import argparse
import asyncio
import json
import math
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI
from ragas.embeddings.base import BaseRagasEmbedding
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy, Faithfulness

ROOT = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
load_dotenv(ROOT / "backend" / ".env")

JUDGE = os.getenv("RAGAS_MODEL", "qwen/qwen4-35b-a3b")
ANSWERS = ROOT / "eval" / "runs" / "answers.json"
OUT = ROOT / "eval" / "runs" / "ragas.json"
PARALLEL = 8        # more than this hits NVIDIA's rate limit


class LocalEmbedding(BaseRagasEmbedding):
    def __init__(self):
        super().__init__()
        from fastembed import TextEmbedding
        self.model = TextEmbedding("BAAI/bge-small-en-v1.5")

    def embed_text(self, text, **kw):
        return next(iter(self.model.embed([text]))).tolist()

    async def aembed_text(self, text, **kw):
        return self.embed_text(text)


async def main(seconds: float) -> None:
    client = AsyncOpenAI(base_url=os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"),
                         api_key=os.environ["NVIDIA_API_KEY"], timeout=60, max_retries=6)
    llm = llm_factory(JUDGE, client=client, max_tokens=6000, temperature=0,
                      extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    faithful, relevant = Faithfulness(llm=llm), AnswerRelevancy(llm=llm, embeddings=LocalEmbedding(), strictness=1)
    answers = json.loads(ANSWERS.read_text(encoding="utf-8"))
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    jobs = [(f"{i}/{s}", a["q"], a[s], a[s]["contexts"] or a["agent"]["contexts"])
            for i, a in answers.items() for s in ("agent", "rag", "llm") if not a[s]["refused"]]
    limit, start = asyncio.Semaphore(PARALLEL), time.time()

    async def one(key, q, r, contexts):
        async with limit:
            if key in done or time.time() - start > seconds:
                return
            try:
                f = await faithful.ascore(user_input=q, response=r["answer"], retrieved_contexts=contexts)
                v = await relevant.ascore(user_input=q, response=r["answer"])
            except Exception as e:
                print(f"{key}: {type(e).__name__}: {str(e)[:200]} (will retry next run)", flush=True)
                return
            score = {k: None if math.isnan(x.value) else round(float(x.value), 3)
                     for k, x in (("faithfulness", f), ("answer_relevancy", v))}
            done[key] = {**score, "judge": JUDGE}
            OUT.write_text(json.dumps(done, indent=1), encoding="utf-8")
            print(key, score, flush=True)

    await asyncio.gather(*(one(*j) for j in jobs))
    print(f"{sum(k in done for k, *_ in jobs)}/{len(jobs)} graded")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=1e9)
    asyncio.run(main(ap.parse_args().seconds))
