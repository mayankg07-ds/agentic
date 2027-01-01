# Oracle Finance — REST API Contract (v1)

Locked at Checkpoint 1 so frontend and backend can develop in parallel.
Base URL: `http://localhost:8000` · All non-health routes under `/api/v1`.

## Envelope

Every endpoint returns:
```json
{ "success": true, "data": { ... }, "error": null }
```
On failure: `{ "success": false, "data": null, "error": {"code": "...", "message": "..."} }`

## Endpoints

### Health
- `GET /health` → `{status, app}`
- `GET /health/components` → `{mongo, chroma, llm_configured, llm_model}`

### Chat (Checkpoint 3)
`POST /api/v1/chat`
```json
// request
{ "query": "Would Buffett buy ITC at today's P/E?", "persona": "auto" | "<id from /personas>", "session_id": "optional" }
// response.data
{
  "answer": "...",
  "persona": "buffett",
  "persona_name": "Warren Buffett",
  "routed_by": "user" | "name" | "topic" | "default",   // how the persona was picked
  "citations": [
    { "chunk_id": "brk1989-014", "book": "Berkshire Letter 1989", "author": "Warren Buffett", "page": 4, "passage": "...", "score": 0.97, "kind": "investor" | "textbook" | "upload" | "market" }   // market: page is null
  ],
  "contexts": ["raw retrieved chunks..."],
  "refused": false,            // true when the sources don't cover the question
  "warnings": ["Figures not found in the sources: 47.3"],
  "trace": [{ "step": "route", "text": "..." }],
  "faithfulness": 0.92,       // share of sentences the sources support (LLM-judged); null if refused or the check failed
  "unsupported": [{ "text": "It dominates its market.", "reason": "market position is not stated" }]
}
```

`POST /api/v1/chat/stream` — same request; replies with one JSON object per line (NDJSON):
```json
{ "type": "step", "step": "search", "text": "Searched Warren Buffett's texts (best match 97%)" }
{ "type": "result", "data": { /* same as /chat */ } }
{ "type": "error", "error": { "code": "...", "message": "..." } }   // instead of a result
```
Steps: `route`, `plan`, `search`, `market`, `write`, `check`, `revise`.

### Personas (Checkpoint 4)
- `GET /api/v1/personas` → `[{id, name, philosophy, source_books[], available}]`
  (`available` is false until that investor's texts are indexed; asking for them returns 400 `PERSONA_UNAVAILABLE`)

### Market (Checkpoint 5)
- `GET /api/v1/market/quote/{symbol}` → `{symbol, name, price, pe, market_cap, currency, as_of, source, ...fundamentals}`
  Missing figures are `null`. 404 `SYMBOL_NOT_FOUND`, 502 `MARKET_UNAVAILABLE`
- `GET /api/v1/market/macro` → `{source, indicators: {id: {label, value, date}}}` (only the 10-year yield without `FRED_API_KEY`)

### Debate (Checkpoint 7)
`POST /api/v1/debate`
```json
// request
{ "topic": "Should ordinary investors just buy index funds?", "persona_a": "lynch", "persona_b": "buffett" }
// response.data
{
  "topic": "...", "persona_a": "lynch", "persona_b": "buffett",
  "transcript": [   // openings (a, b), then rebuttals (a, b); no rebuttals if a side has nothing to say
    { "side": "a", "round": "opening" | "rebuttal", "persona": "lynch", "persona_name": "Peter Lynch",
      "answer": "...", "citations": [...], "refused": false, "warnings": [], "faithfulness": 1.0, "unsupported": [] }
  ],
  "verdict": { "answer": "...", "faithfulness": 1.0, "unsupported": [] },   // null if neither side's texts cover it
  "trace": [...]
}
```
Errors: 400 `SAME_PERSONA` or `PERSONA_UNAVAILABLE`, 422 for a blank topic, 502/503 as for `/chat`.

`POST /api/v1/debate/stream` — same request, NDJSON like `/chat/stream`, plus each turn as soon as it is ready:
```json
{ "type": "turn", "data": { /* one transcript entry */ } }
```
Steps: `search`, `market`, `opening`, `rebuttal`, `judge`.

### Portfolio (Checkpoint 7)
- `GET/POST/DELETE /api/v1/portfolio/holdings`
- `GET /api/v1/portfolio/thesis-check` → per-holding, per-persona verdicts

### Ingestion (Checkpoint 7)
- `POST /api/v1/ingest/upload` (multipart PDF) → `{doc_id, chunks_indexed}`

## Citation object (canonical)
```json
{ "chunk_id": "str", "book": "str", "author": "str", "page": 0, "passage": "str", "score": 0.0, "kind": "investor" }
```

## Chunk metadata contract (ChromaDB)
`{book, author, page, chunk_id, persona_tag}` — set at ingestion (Checkpoint 2), consumed by retrieval + citation renderer.
