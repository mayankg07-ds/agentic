"""Copy your own books into ingestion/corpus under the names the app expects.

    python ingestion/prepare_books.py "C:/Users/you/Downloads"                # every book found
    python ingestion/prepare_books.py "C:/Users/you/Downloads" lynch dalio    # only these authors

Two editions mix in other people's writing, which would be credited to the wrong person:
  - The Intelligent Investor (revised ed.): Jason Zweig's commentary and footnotes
  - The Most Important Thing Illuminated: notes by Greenblatt, Johnson, Klarman and Davis
Their text is removed from the copy, as are prefaces by others and indexes. Pages are blanked,
never deleted, so page numbers still match the PDF. The originals are not changed.

The corpus folder is git-ignored: books stay on this machine.
"""

import re
import shutil
import sys
from pathlib import Path

import pymupdf

CORPUS = Path(__file__).resolve().parent / "corpus"


def lines(page):
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            spans = [s for s in ln["spans"] if s["text"].strip()]
            if spans:
                yield spans


def erase(page, spans) -> None:
    for s in spans:       # a thin strip through the middle, so the lines above and below survive
        r = pymupdf.Rect(s["bbox"])
        mid = (r.y0 + r.y1) / 2
        page.add_redact_annot(pymupdf.Rect(r.x0, mid - 1, r.x1, mid + 1))
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)


def blank(page) -> None:
    page.add_redact_annot(page.rect)
    page.apply_redactions()


def blank_index(doc) -> None:
    """Everything from the 'Index' heading in the last quarter of the book onwards."""
    for p in range(len(doc) * 3 // 4, len(doc)):
        first = doc[p].get_text().strip()[:40].splitlines()
        if first and first[0].strip().lower() == "index":
            for q in range(p, len(doc)):
                blank(doc[q])
            return


def graham(doc) -> None:
    """Graham is set in Palatino, Zweig in Akzidenz Grotesk."""
    keep = False
    for page in doc:
        heads = [s for ln in lines(page) for s in ln if s["size"] >= 15.9]
        text = " ".join(s["text"] for s in heads)
        if heads and heads[0]["font"].startswith("Palatino"):
            keep = not re.search(r"Contents|Preface|A Note About|Appendixes|Endnotes|Acknowledg|Index", text)
        elif re.search(r"COMMENTARY ON|About the Authors|Credits", text):
            keep = False
        if keep:
            erase(page, [s for ln in lines(page) for s in ln if s["font"].startswith("Akzidenz")])
        else:
            blank(page)


def marks_illuminated(doc) -> None:
    """Notes are small type that starts with a bold name; Marks's own notes are kept."""
    toc = {t.strip(): p for _, t, p in doc.get_toc()}
    first, last = toc["Introduction"] - 1, toc["About the Contributors"] - 1
    dropping = False
    for page in doc:
        if not first <= page.number < last:
            blank(page)
            continue
        gone = []
        for spans in lines(page):
            name = re.match(r"([A-Z][A-Z. ]+):", spans[0]["text"].strip())
            if spans[0]["size"] > 12:
                dropping = False
            elif name and "Bold" in spans[0]["font"]:
                dropping = name[1] != "HOWARD MARKS"
            if dropping:
                gone += spans
        erase(page, gone)


# file name pattern in the source folder -> (name in the corpus, clean-up)
BOOKS = [
    (r"one.up.on.wall.street", "lynch_1989_one-up-on-wall-street", blank_index),
    (r"beating.the.street", "lynch_1993_beating-the-street", blank_index),
    (r"the.intelligent.investor", "graham_1973_the-intelligent-investor", graham),
    (r"the.most.important.thing", "marks_2013_the-most-important-thing-illuminated", marks_illuminated),
    (r"^principles-for-navigating-big-debt-crises", "dalio_2018_big-debt-crises", None),
]


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    found = sorted(Path(sys.argv[1]).glob("*.pdf"))
    CORPUS.mkdir(exist_ok=True)
    wanted = sys.argv[2:]
    for pattern, stem, clean in BOOKS:
        if wanted and stem.split("_")[0] not in wanted:
            continue
        src = next((p for p in found if re.search(pattern, p.stem, re.IGNORECASE)), None)
        out = CORPUS / f"{stem}.pdf"
        if out.exists():
            print(f"skip   {out.name} (already there)")
        elif not src:
            print(f"-      {stem}: not found")
        elif clean is None:
            shutil.copyfile(src, out)
            print(f"copied {src.name} -> {out.name}")
        else:
            with pymupdf.open(src) as doc:
                before = sum(len(p.get_text()) for p in doc)
                clean(doc)
                after = sum(len(p.get_text()) for p in doc)
                doc.save(out, garbage=3, deflate=True)
            print(f"copied {src.name} -> {out.name} (kept {after / before:.0%} of the text)")


if __name__ == "__main__":
    main()
