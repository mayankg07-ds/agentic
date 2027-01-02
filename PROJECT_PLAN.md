# Oracle Finance — Build Plan (Checkpoints & Checklists)

> A Multi-Investor RAG Agent for grounded financial advice, portfolio guidance, and live market analysis.
> Built AI-assisted. Ordered by **dependency**, not calendar. Finish a checkpoint before starting the next.

---

## 0. Scope Tiers (decide what you're actually building)

Don't build everything at once. Tag each feature and protect the core.

- **CORE (must ship):** ingestion → vector DB, RAG Q&A with **citations**, 3 personas
  (Buffett, Lynch, Dalio), live market grounding, research agent with a visible trace, chat UI,
  Debate Mode, evaluation scores.
- **PLUS (build after core is solid):** Graham + Ackman + Marks personas, buy checklist,
  compare investors, PDF upload, chat history, on-demand portfolio check.
- **STRETCH (only if core+plus done):** backtester, Indian-market cross-validation, research paper.
- **CUT:** LoRA fine-tuned router. A prompt/embedding classifier should be enough.

**LangGraph is used in two places only:** the research agent (Checkpoint 5) and Debate Mode
(Checkpoint 7). Ingestion, retrieval, market data and the API stay in plain Python.

---

## Checkpoint 1 — Foundations & scaffolding
**Exit criterion:** repo runs; FastAPI + MongoDB + ChromaDB all reachable with a "hello world".

- [x] `git init`, monorepo: `/backend` `/frontend` `/ingestion` `/eval` `/notebooks`
- [x] FastAPI skeleton with `/health`, Pydantic models, CORS
- [x] MongoDB Atlas M0 free cluster connected (Motor async driver)
- [x] ChromaDB installed and persisting locally
- [x] `.env` + config loader for API keys (Gemini, FRED, Mongo URI)
- [x] `LLMClient` abstraction (swap Gemini/Claude behind one interface) — do NOT hard-wire one LLM (Note: Using NVIDIA Nemotron instead of Gemini)
- [x] **Team: lock the REST API contract** (endpoints + request/response JSON) so front/back move in parallel
- [x] React (Vite) + Tailwind app boots, Axios wired to backend

## Checkpoint 2 — Corpus & ingestion pipeline ✅ Done
**Exit criterion:** a raw similarity query returns sensible passages (LLM not involved yet).

- [x] Free corpus: `python ingestion/download_corpus.py` (letters, memos, MIT + NYU notes)
- [x] All 48 Buffett letters, 1977–2024 (30 added). The 2025 letter is by his successor, so it is left out
- [ ] Books obtained by hand (see "Books to obtain"): local/demo only, never committed
- [x] PyMuPDF parser extracting text **+ page numbers** (incl. table detection → `[TABLE]` chunks)
- [x] Chunking (recursive/semantic, ~350 tokens / 1500 chars, ~15% overlap)
- [x] Rich metadata per chunk: `book`, `author`, `page`, `chunk_id`, `persona_tag`
- [x] Embeddings via local `sentence-transformers` (`BAAI/bge-small-en-v1.5`)
- [x] Index into ChromaDB; verify with a manual query script (`ingestion/query_test.py`)
- [x] Hybrid retrieval: dense + keyword (BM25) fusion, cross-encoder rerank (`ms-marco-MiniLM-L-6-v2`)
- [x] Target **10+ sources** indexed across 3+ investors

## Checkpoint 3 — RAG Q&A with citations (the headline feature)
**Exit criterion:** ask a question → get an answer with exact passage + book + author + page, verified against retrieved chunks.

- [x] Retrieval: query → top-k chunks (used inside `/chat`, no separate endpoint)
- [x] Reranking and query rewriting
- [x] Prompt template forcing **citations tied to retrieved chunks**
- [x] Post-generation guard: drop fabricated citations, flag unverified quotes
- [x] `/chat` endpoint returns `{answer, citations[], contexts[]}`
- [x] React chat UI + **Citation Renderer** component (click to expand source passage)
- [x] Offline tests (fake LLM, fake search)
- [x] Live check: real questions through the real model; model replaced (old one retired by NVIDIA)
      and token limits raised
- [x] Cut answer time to ~6-10 s (reasoning off, models loaded at startup)
- [ ] Pin dependency versions; GitHub Actions for tests, lint and build

## Checkpoint 4 — Investor personas & routing
**Exit criterion:** user picks or is auto-routed to a persona; each gives distinctly different, in-character, sourced answers.

- [x] Eval set (`eval/questions.json`, 24 questions + routing checks) and baseline
      | `eval/run_eval.py` | Checkpoint 3 | Checkpoint 4 |
      |---|---|---|
      | Right investor picked | 13/32 (41%) | 29/32 (91%); 15/16 on held-out questions |
      | Right document found | 9/22 (41%) | 18/22 (82%) |
      | Right page found | 9/15 (60%) | 12/15 (80%) |

- [x] Personas live: Buffett, Marks, Ackman, Dalio, Lynch, Graham
- [x] Each persona searches its own texts **plus** the shared `reference` layer (MIT, Damodaran),
      labelled "Textbook" in citations
- [x] `GET /personas` + persona switcher in UI
- [x] Auto router: investor named in the question, else topic similarity + passage evidence (no LLM call)
- [x] Eval questions for Lynch's books and Big Debt Crises: right book 10/11, right page 8/9
- [x] Rebalanced routing after adding them (bigger books were winning on one lucky passage):
      25/32 → 28/32, held out 13/16 → 14/16, now across five investors
- [x] Eval questions for Graham's and Marks's books. All book questions: right investor 21/22, right
      document 21/22, right page 19/20; the main set did not change (28/32, 17/22, 12/15)
- [x] After adding the 30 letters: book questions 26/27, 26/27, 24/25 (five new ones, all found); held-out
      routing still 14/16; main set down by one each (27/32, 16/22, 11/15). One miss now finds Buffett's 1994
      letter on intrinsic value instead of the owner's manual; the other sends a question about replacing a
      CEO to Buffett, not Ackman. The 52-question benchmark has not been rerun since
- [x] Both books are commentary editions, so other people's text is removed from the app's copy and
      checked: none of Graham's or Marks's own text lost on the pages kept
- [ ] Graham's appendixes are left out; "The New Speculation in Common Stocks" is his and could be added
- [ ] MIT slides with formulas extract poorly (e.g. modified duration); find a prose source

## Checkpoint 5 — Live market grounding + research agent
**Exit criterion:** "Would Buffett buy this at today's P/E?" pulls real numbers and reasons over them, and the UI shows the steps taken.

- [x] yfinance: price, P/E, market cap, fundamentals (US + Indian `.NS` / `.BO` tickers; no NSEpy)
- [x] FRED API for macro indicators (rates, inflation, unemployment)
- [x] `FRED_API_KEY` added and tested live: Fed funds rate, 10-year yield, inflation, unemployment
- [x] Caching for market data (avoid rate limits / repeat calls)
- [x] LangGraph agent: route → plan → search + market data → answer → check → one revision
- [x] Check every figure in an answer against its sources
- [x] Honest refusal when the sources don't cover the question
- [x] Stream the agent's steps to the UI (the answer arrives whole, after it has been checked)
- [x] Retry loop built, tested and **dropped**: the first search already found the expected document
      on 30/30 answerable questions, and retrying added 10–29 s (on battery). It did raise match
      scores on 4 of the 6 that retried; recheck with passage-level tests in Checkpoint 6
- [x] Compare answer quality against the plain pipeline: level on quality, better coverage (Checkpoint 6)
- [ ] Local search is ~10× slower on battery; demo plugged in, or try a smaller reranker

## Checkpoint 6 — Evaluation & hallucination guard
**Exit criterion:** every answer shows a faithfulness score; you have a benchmark table.

- [x] Grow the eval set to 52 questions, incl. 7 that should be refused and 4 that need live data
- [x] RAGAS wired: faithfulness + answer relevancy, with a different company's model as judge
- [ ] RAGAS context precision/recall: needs written reference answers. Until then, retrieval is scored
      by expected document and page (`eval/run_eval.py`)
- [x] Support score **displayed as a badge on every answer**; unsupported sentences are listed
- [x] Unsupported sentences trigger the one rewrite, which is kept only if it is better
- [x] Measure the checker itself: 40 hand-labelled sentences, caught 17 of 18 unsupported ones, no
      false alarms (`eval/judge_check.py`). It missed a ranking claim about a table
- [ ] Live-data answers sometimes still open with a flat "No", against the prompt's rule
- [x] Benchmark report: model alone vs plain RAG vs research agent

| 52 questions | Model alone | Plain RAG | Research agent |
|---|---|---|---|
| Support score, RAGAS with an independent judge | 43% | 93% | 94% |
| Support score, our own checker (favours the agent) | 42% | 98% | 100% |
| Answer relevancy, RAGAS | 0.82 | 0.85 | 0.81 |
| Cites the expected document | 0/41 | 39/41 | 40/41 |
| Wrongly refused an answerable question | 1/45 | 6/45 | 1/45 |
| Refused an unanswerable question | 5/7 | 7/7 | 5/7 |

- Retrieval is what makes answers trustworthy. The model alone isn't always wrong, but under half of what
  it says can be traced to the sources.
- On the 39 questions both answered, the agent and plain RAG are level (94% vs 93%, within noise). The
  agent's gain is coverage: it answers the live-data questions that plain RAG has to refuse.
- In its two non-refusals the agent quoted today's price and said the investor's texts hold no view
  or forecast. Nothing was made up, but they count as misses.
- All three systems use the same model. The RAGAS judge is a different company's model.

## Checkpoint 7 — Debate Mode and PLUS features
**Exit criterion:** core is rock-solid; these add demo wow-factor.

- [x] **Debate Mode (CORE, LangGraph):** both openings → both rebuttals → neutral judge, each side
      sourced only from its own texts and checked like any other answer (about 15–40 s)
- [x] Price questions also search for how that investor judges a price (Lynch: P/E against growth;
      Buffett: his acquisition criteria). Used in normal chat too
- [ ] A side sometimes misses its best passage, so the same debate can be stronger or weaker from run to run
- [ ] Chat still says "X's texts do not mention..." after reading only a few passages; Debate Mode
      limits that claim to the passages found. Do the same in chat
- [x] **Buy checklist:** met / partly / not met per criterion, each with an exact quote, its page and the
      company's figures. Buffett, Lynch and Ackman; no language model, so results are repeatable
- [x] Says whether each cutoff is the book's or ours, and lists what numbers can't settle
- [x] Graham's checklist: six of his seven defensive tests, all with his own cutoffs
- [x] **Compare investors:** one question, two or three cited answers side by side, then a neutral summary
      (about 12–40 s). Everyone is judged on the same live figures
- [ ] The support score can miss a summary that credits a point to the wrong investor. The instructions
      now prevent the case found (3 of 3 wrong before, 0 of 3 after), but the checker itself should catch it
- [x] **Upload your own PDF** (up to 25 MB, 600 pages, 5 documents): ask what it says, or how an investor would
      see the company in it. Visible only to that browser; removing it also clears its passages from past chats
- [x] A question only about the document is answered from the document alone. In testing it had filled a gap
      from an old Berkshire letter and said "the document reports"
- [x] Found on the way: BRK.A was looked up as an unrelated company; printed fractions (1½) no longer trigger
      false "figure not found" warnings
- [ ] Uploads in Compare and Debate; scanned PDFs (OCR)
- [x] **Chat history** in MongoDB: past chats can be reopened, continued or deleted. No accounts; each
      browser sees only its own. Book passages are not stored, and chat still works if MongoDB is down
- [x] Follow-up questions ("what about Apple?") are completed from the conversation first, so search and
      every check run on a full question; the answer shows how the question was understood
- [x] **Portfolio check:** up to 15 holdings against all four checklists, with each one's share of the total across
      currencies. Same code as the checklist, no language model; the list stays in the browser
- [x] **Redesign:** investors are books on a shelf (thickness = texts indexed) and sources sit in a ruled margin
      beside the answer. Same shelf on every page; works down to 320 px
- [x] **Demo and guided tour:** 12 steps across all pages, on real saved answers, so it needs no backend.
      `?demo` at the end of the link opens it. `frontend/scripts/record-demo.mjs` refreshes the answers
- [x] Found on the way: follow-ups after a document question were asked about the investor ("Ray Dalio's profit"),
      and rounding could show "15.0 times" as failing a limit of 15
- [x] Benchmark rerun after the new books, letters and prompts, with 16 more questions (68 now):
      `eval/results/checkpoint7.json`, table in the README. On the original 52 the agent is level with
      Checkpoint 6: 92% support against 94%, and it correctly refused 6 of 7 unanswerable questions, up from 5
- [ ] Buffett answers about a company today lean on his criteria for buying whole businesses, so they comment on
      deal size, which doesn't matter for a shareholder

## Checkpoint 8 — STRETCH / research contributions
**Exit criterion:** only start if Checkpoints 1–7 are done and stable.

- [ ] Historical Backtester: test one cited rule (e.g. Lynch PEG<1) on NSE/BSE historical data
- [ ] Cross-market thesis validation (US philosophy vs Indian market data)
- [ ] Research paper: multi-persona RAG + RAGAS hallucination evaluation

## Checkpoint 9 — Harden, deploy, document
- [ ] Caching + async perf pass
- [ ] Dockerize backend; deploy backend (Render/Railway), frontend (Vercel/Netlify)
- [ ] Error handling, rate-limit handling, loading states in UI
- [ ] README + architecture diagram + final RAGAS benchmark report
- [ ] Demo script / walkthrough

---

## Books to obtain (by hand)

Run `python ingestion/prepare_books.py <folder with the PDFs>`: it copies and renames them. By hand:
save text-based PDFs (not scans, no copy protection) in `ingestion/corpus/` with **exactly** these
names, since the name sets the title, author and persona. If the edition differs, change the year.
Use the script for editions with other people's commentary (Jason Zweig's Graham, "Illuminated" Marks).
It removes their text, which would otherwise be credited to the wrong person.

| Priority | Book | Filename |
|---|---|---|
| ✅ | One Up on Wall Street — Lynch | `lynch_1989_one-up-on-wall-street.pdf` |
| ✅ | Big Debt Crises — Dalio | `dalio_2018_big-debt-crises.pdf` |
| ✅ | The Intelligent Investor — Graham | `graham_1973_the-intelligent-investor.pdf` |
| ✅ | Beating the Street — Lynch | `lynch_1993_beating-the-street.pdf` |
| 3 | The Changing World Order — Dalio | `dalio_2021_the-changing-world-order.pdf` |
| ✅ | The Most Important Thing — Marks | `marks_2011_the-most-important-thing.pdf` |

Then run `python ingestion/ingest_corpus.py <name without .pdf>`.

---

## Resources Required

### Accounts / software (all have free tiers)
| Need | Choice | Cost |
|---|---|---|
| LLM generation | NVIDIA NIM (Nemotron) | Free tier |
| LLM fallback | Anthropic Claude API (Haiku cheap) | Pay-as-you-go, optional |
| Embeddings | `sentence-transformers` local / `text-embedding-004` | Free (local) |
| Vector DB | ChromaDB (local) | Free |
| Vector DB (prod, optional) | Pinecone starter | Free tier |
| Database | MongoDB Atlas M0 | Free |
| Market data | yfinance | Free |
| Macro data | FRED API (free key) | Free |
| Eval | RAGAS (OSS) | Free |
| PDF parsing | PyMuPDF | Free |
| Hosting | Render/Railway + Vercel/Netlify + HF Spaces | Free tiers |
| CI / VCS | GitHub + Actions | Free |

**Realistic cash budget: ₹0 for CORE.** The only likely paid item is minor LLM API overage. The whole core can run on ₹0.

### Compute
- **Dev:** any 8–16GB RAM laptop (ChromaDB + local embeddings run on CPU).

### Data / copyright (important)
- **Free & publishable:** Berkshire letters 1977–2024, Dalio *Principles* (free PDF),
  SEC EDGAR filings, public investor letters/essays, FRED macro data.
- **Copyrighted — local/demo only, cite in report, don't redistribute:** *Intelligent Investor*,
  *One Up on Wall Street*, *Security Analysis*, *Common Stocks and Uncommon Profits*.
- Get faculty guide sign-off on the data approach before any **public** deployment.

### Skills to line up
- Python async + FastAPI + Pydantic · RAG fundamentals (chunking, embeddings, vector search,
  reranking, prompt design) · React + Tailwind + streaming responses · MongoDB modeling ·
  LangGraph · Docker + one deploy target.

### Team split (from PDF)
- **A — RAG/LLM:** ingestion, chunking, vector DB, retrieval/rerank, RAGAS.
- **B — Agent Logic:** persona prompts/routing, Debate Mode, market grounding, portfolio loop, backtester.
- **C — Frontend/Data/DevOps:** React chat + citation renderer, dashboard, upload UI, Mongo layer, Docker/deploy/CI.

---

## Top Risks
- **Agent loops add latency** → cap retries at 2; keep them only if the eval set improves.
- **Copyright on books** → free corpus for public deploy, copyrighted local-only.
- **Weak retrieval** → invest in chunking + reranking early; measure with RAGAS.
- **Citation fabrication** → verify cited chunks were actually retrieved.
- **Scope creep** → enforce tiers; don't start PLUS until CORE demos cleanly.
