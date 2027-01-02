# Oracle Finance: frontend

React (Vite) and Tailwind.

```bash
npm install
npm run dev        # http://localhost:5173, expects the backend on :8000
npm run build
npm run lint
```

## Where things are
- `src/App.jsx`: the pages, and demo mode
- `src/components/Shelf.jsx`: the investors as books, used to pick who answers on every page
- `src/components/AnswerCard.jsx`: an answer with its sources in the margin
- `src/services/api.js`: every backend call
- `src/index.css`: colours, type and the few custom styles

## Design rules
- Highlighter yellow means "this is the part being pointed at": a citation, a quote, the current page.
- Each investor has one cloth colour, in `src/lib/investors.js`. It says who, never good or bad.
- Results are shown by shape and word as well as colour.
- Type: Besley for headings and book spines, Libre Franklin for everything else. Both are bundled.

## The demo
`/?demo` (or "Take the demo tour") runs on `src/demo/data.json`: real answers saved from the app, with book
passages cut to short excerpts. It needs no backend. The tour's steps are in `src/demo/tour.js`.

To refresh the answers, start the backend and run:
```bash
node scripts/record-demo.mjs path/to/sample-report.pdf --fresh
```
Then read them before committing, since this is what visitors see first.
