# Oracle Finance

A multi-investor RAG agent: ask about investing or a company today, and get an answer grounded in what great investors
actually wrote (Buffett, Graham, Lynch, Marks, Dalio, Ackman), **cited to the exact passage, book and page**.
For education, not financial advice.

> Plan & checklists: [PROJECT_PLAN.md](PROJECT_PLAN.md) · API spec: [API_CONTRACT.md](API_CONTRACT.md)

## Stack
- **Backend:** FastAPI (Python), MongoDB (Motor), ChromaDB
- **LLM:** NVIDIA NIM — Nemotron (OpenAI-compatible API)
- **Embeddings:** sentence-transformers (local, free)
- **Frontend:** React (Vite) + TailwindCSS + Axios
- **Compare:** one question, two or three investors' cited answers side by side, with a neutral summary
- **Debate Mode:** two investors argue a question from their own writings, then a neutral judge sums up
- **Buy checklist:** an investor's own criteria, quoted and cited, checked against a company's accounts by plain arithmetic
- **Your own PDFs:** add a company report and ask what it says, or how an investor would see it
- **Portfolio check:** every holding against every checklist, in one grid
- **Demo:** a guided tour on saved real answers, with no backend needed (`?demo`)
- **Chat history:** past chats in MongoDB, with follow-up questions ("what about Apple?")
- **Agent:** LangGraph (plan → search + live data → write → check → one rewrite)
- **Eval:** RAGAS, plus a per-answer support score checked against hand-labelled sentences

## Results
| 68 questions | Model alone | Plain RAG | Research agent |
|---|---|---|---|
| Support score, RAGAS with an independent judge | 43% | 92% | 93% |
| Support score, our own checker (favours the agent) | 43% | 97% | 100% |
| Answer relevancy, RAGAS | 0.83 | 0.83 | 0.81 |
| Cites the expected document | 0/57 | 52/57 | 55/57 |
| Wrongly refused an answerable question | 2/61 | 5/61 | 1/61 |
| Refused an unanswerable question | 3/7 | 6/7 | 6/7 |

- Retrieval is what makes answers trustworthy. The model alone isn't always wrong, but under half of what
  it says can be traced to the sources.
- On the 56 questions both answered, the agent and plain RAG are level (92% vs 92%, within noise). The
  agent's gain is coverage: it answers the live-data questions that plain RAG has to refuse.
- In its one non-refusal the agent said Dalio's texts don't mention Nvidia, then gave today's figures
  anyway. Nothing was made up, but it counts as a miss.
- All three systems use the same model. The RAGAS judge is a different company's model.

Reproduce: `python eval/benchmark.py run`, then `eval/ragas_score.py` (see `eval/requirements.txt`),
then `python eval/benchmark.py report`.

## Quick start

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env           # then fill in NVIDIA_API_KEY etc.
uvicorn app.main:app --reload --port 8000
```
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health · Components: http://localhost:8000/health/components

### Frontend
```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173
```
To look around without the backend or any keys, open http://localhost:5173/?demo for the guided tour.

## Repo layout
```
backend/     FastAPI app (app/core = config, llm, db, vectorstore; app/routers = endpoints)
frontend/    React chat UI + citation renderer
ingestion/   PDF → chunks → ChromaDB pipeline (Checkpoint 2)
eval/        RAGAS eval set + benchmark scripts (Checkpoint 6)
notebooks/   experiments
```

## Corpus
From the repo root, with the backend venv active:
```bash
python ingestion/download_corpus.py                 # fetch the free sources
python ingestion/ingest_corpus.py                   # index every PDF
python ingestion/ingest_corpus.py berkshire_1989    # index just one
```
PDFs and the index stay local (git-ignored). Books to add by hand are listed in PROJECT_PLAN.md.
