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
{ "query": "Would Buffett buy ITC at today's P/E?", "persona": "auto" | "<id from /personas>", "session_id": "optional", "conversation_id": "optional, continues that chat" }
// response.data
{
  "answer": "...",
  "persona": "buffett",
  "persona_name": "Warren Buffett",
  "routed_by": "user" | "name" | "topic" | "conversation" | "default",   // how the persona was picked
  "citations": [
    { "chunk_id": "brk1989-014", "book": "Berkshire Letter 1989", "author": "Warren Buffett", "page": 4, "passage": "...", "score": 0.97, "kind": "investor" | "textbook" | "upload" | "market" }   // market: page is null
  ],
  "contexts": ["raw retrieved chunks..."],
  "refused": false,            // true when the sources don't cover the question
  "warnings": ["Figures not found in the sources: 47.3"],
  "trace": [{ "step": "route", "text": "..." }],
  "faithfulness": 0.92,       // share of sentences the sources support (LLM-judged); null if refused or the check failed
  "unsupported": [{ "text": "It dominates its market.", "reason": "market position is not stated" }],
  "from_document": false,      // true if the question was only about the user's own document
  "question": null,            // for a follow-up: the complete question it was understood as
  "conversation_id": "..."     // null if it was not saved (no session_id, or MongoDB is down)
}
```

`POST /api/v1/chat/stream` — same request; replies with one JSON object per line (NDJSON):
```json
{ "type": "step", "step": "search", "text": "Searched Warren Buffett's texts (best match 97%)" }
{ "type": "result", "data": { /* same as /chat */ } }
{ "type": "error", "error": { "code": "...", "message": "..." } }   // instead of a result
```
Steps: `understand` (follow-ups only), `route`, `plan`, `search`, `document`, `market`, `write`, `check`, `revise`.

### Past chats (Checkpoint 7)
Every request needs an `X-Session-Id` header (the browser's anonymous id) and only sees that id's chats.
- `GET /api/v1/conversations` → `[{id, title, updated_at}]`, newest first, at most 50
- `GET /api/v1/conversations/{id}` → `{id, title, turns: [{question, data}]}` (`data` as in `/chat`, without `contexts` and `queries`)
- `DELETE /api/v1/conversations/{id}` → `true`

Errors: 404 `NOT_FOUND` (also for someone else's chat), 503 `HISTORY_UNAVAILABLE`.

### Personas (Checkpoint 4)
- `GET /api/v1/personas` → `[{id, name, philosophy, source_books[], available, has_checklist}]`
  (`available` is false until that investor's texts are indexed; asking for them returns 400 `PERSONA_UNAVAILABLE`)

### Market (Checkpoint 5)
- `GET /api/v1/market/quote/{symbol}` → `{symbol, name, price, pe, market_cap, currency, as_of, source, ...fundamentals}`
  Missing figures are `null`. 404 `SYMBOL_NOT_FOUND`, 502 `MARKET_UNAVAILABLE`
- `GET /api/v1/market/macro` → `{source, indicators: {id: {label, value, date}}}` (only the 10-year yield without `FRED_API_KEY`)

### Compare (Checkpoint 7)
`POST /api/v1/compare`
```json
// request: two or three different investors
{ "question": "Is Coca-Cola attractive at today's price?", "personas": ["buffett", "graham", "lynch"] }
// response.data
{
  "question": "...",
  "answers": [{ "persona": "buffett", "persona_name": "Warren Buffett", "answer": "...", "citations": [...],
                "refused": false, "warnings": [], "faithfulness": 1.0, "unsupported": [] }],   // in the order asked
  "summary": { "answer": "...", "faithfulness": 1.0, "unsupported": [] },   // null if fewer than two could answer
  "trace": [...]
}
```
`POST /api/v1/compare/stream` — NDJSON like `/chat/stream`, plus `{ "type": "answer", "data": {...} }` as each is ready.
Errors: 400 `SAME_PERSONA`, 400 `PERSONA_UNAVAILABLE`.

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

### Buy checklist (Checkpoint 7)
`POST /api/v1/checklist` — no language model: quoted criteria plus arithmetic on yearly accounts
```json
// request (company: a name or a ticker)
{ "company": "ITC", "persona": "buffett" }
// response.data
{
  "persona": "buffett", "persona_name": "Warren Buffett", "symbol": "ITC.NS", "name": "ITC Limited",
  "currency": "INR", "price": 297.65, "pe": 19.75, "as_of": "...", "source": "Yahoo Finance",
  "met": 2, "measured": 3,                 // "unknown" criteria are not counted in measured
  "criteria": [{
    "id": "debt", "title": "Little or no debt", "status": "pass" | "mixed" | "fail" | "unknown",
    "finding": "Debt is 1% of equity in its latest quarterly figures.", "rule": "Debt up to 50% of equity. Above 100% is a fail.",
    "cutoff": "book" | "ours",             // does the text give the number, or did we choose it?
    "quote": "...", "citation": { /* see below */ }
  }],
  "judge": [{ "question": "...", "quote": "...", "citation": {...} }],   // what figures can't settle
  "years": [{ "year_end": "2026-03-31", "net_income": 0, "equity": 0, "total_debt": 0, "long_term_debt": 0, "free_cash_flow": 0, "shares": 0, "current_assets": 0, "current_liabilities": 0 }],
  "financial_currency": "INR", "note": "..."
}
```
Errors: 400 `NO_CHECKLIST` (Marks, Dalio), `NOT_A_COMPANY` (funds) or `PERSONA_UNAVAILABLE`, 404 `SYMBOL_NOT_FOUND`, 502 `MARKET_UNAVAILABLE`.

### Portfolio (Checkpoint 7)
- `POST /api/v1/portfolio` `{holdings: [{company, shares?}]}` (1 to 15; `company` is a name or ticker) →
```jsonc
{
  "holdings": [{"symbol", "name", "currency", "price", "shares", "value", "weight_pct", "as_of",
                "not_checked": null,   // why, for a fund
                "checks": {"buffett": {"met": 2, "measured": 3, "criteria": [{"id", "title", "status", "finding"}]}}}],
  "investors": [{"id", "name", "met", "measured"}],   // totals over all holdings
  "failed": [{"company", "message"}],                 // not found; the others are still checked
  "why_no_weights": null,                             // e.g. a share count is missing
  "note": "..."
}
```
No language model, and nothing is stored: the browser keeps the list. The full checklist for one cell is `POST /checklist`.

### Your documents (Checkpoint 7)
Every request needs an `X-Session-Id` header and only sees that id's documents. Chat uses them when `session_id` is the same.
- `GET /api/v1/documents` → `[{doc_id, title, pages}]`
- `POST /api/v1/documents` (multipart, one PDF in `file`) → `{doc_id, title, pages, warnings[]}`
- `DELETE /api/v1/documents/{doc_id}` → `true`

Errors: 400 `NOT_A_PDF`, `UNREADABLE_PDF` (password), 413 `TOO_LARGE`, 422 `NO_TEXT` (scanned), 409 `TOO_MANY_DOCUMENTS`, 404 `NOT_FOUND`.

## Citation object (canonical)
```json
{ "chunk_id": "str", "book": "str", "author": "str", "page": 0, "passage": "str", "score": 0.0, "kind": "investor" }
```

## Chunk metadata contract (ChromaDB)
`{book, author, page, chunk_id, persona_tag}` — set at ingestion (Checkpoint 2), consumed by retrieval + citation renderer.
