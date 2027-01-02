"""Download the freely available corpus into ingestion/corpus/ (git-ignored).

    python ingestion/download_corpus.py          # fetch whatever is missing
    python ingestion/download_corpus.py --list   # show the manifest only

Only official publisher sites are used. Each file is checked (real PDF, readable
text) before it is saved, so an interrupted download never reaches the corpus.
Books that must be obtained by hand are listed in PROJECT_PLAN.md.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

CORPUS = Path(__file__).resolve().parent / "corpus"
BRK = "https://www.berkshirehathaway.com"
OAK = "https://www.oaktreecapital.com/docs/default-source/memos"
MIT = "https://ocw.mit.edu/courses/15-401-finance-theory-i-fall-2008"
PSH = "https://assets.pershingsquareholdings.com"
NYU = "https://pages.stern.nyu.edu/~adamodar/pdfiles/eqnotes"

# file stem -> URL. The stem sets book/author/persona (see SOURCES in ingestion.py).
MANIFEST: dict[str, str] = {
    # Buffett. Older letters exist only as HTML and are printed to PDF, so their
    # page numbers are those of our PDF, not of an official document.
    # Stops at 2024: the 2025 letter was written by his successor, so it must not be credited to him.
    **{f"berkshire_{y}": f"{BRK}/letters/{y}.html" for y in (*range(1977, 1989), *range(1990, 1996), 1997)},
    **{
        f"berkshire_{y}": f"{BRK}/letters/{y}ltr.pdf"
        for y in (*range(2003, 2008), *range(2009, 2020), *range(2021, 2025))
    },
    "berkshire_1998": f"{BRK}/letters/1998pdf.pdf",
    "berkshire_1999": f"{BRK}/letters/final1999pdf.pdf",
    "berkshire_2000": f"{BRK}/letters/2000pdf.pdf",
    "berkshire_2002": f"{BRK}/letters/2002pdf.pdf",
    "buffett_1996_berkshire-owners-manual": f"{BRK}/ownman.pdf",
    # Marks
    "marks_2000_bubble": f"{OAK}/2000-01-02-bubble.pdf",
    "marks_2003_the-most-important-thing-memo": f"{OAK}/2003-07-01-the-most-important-thing.pdf",
    "marks_2006_risk": f"{OAK}/2006-01-19-risk.pdf",
    "marks_2008_nobody-knows": f"{OAK}/2008-09-19-nobody-knows.pdf",
    "marks_2015_its-not-easy": f"{OAK}/2015-09-09-its-not-easy.pdf",
    "marks_2021_something-of-value": f"{OAK}/something-of-value.pdf",
    "marks_2022_sea-change": f"{OAK}/sea-change.pdf",
    "marks_2023_taking-the-temperature": f"{OAK}/taking-the-temperature.pdf",
    "marks_2024_the-folly-of-certainty": f"{OAK}/the-folly-of-certainty.pdf",
    "marks_2024_the-indispensability-of-risk": f"{OAK}/the-indispensability-of-risk.pdf",
    "marks_2025_on-bubble-watch": f"{OAK}/on-bubble-watch.pdf",
    "marks_2025_the-calculus-of-value": f"{OAK}/the-calculus-of-value.pdf",
    # Ackman
    "pershing_2021": f"{PSH}/2022/03/30135611/Pershing-Square-Holdings-Ltd.-2021-Annual-Report-1.pdf",
    "pershing_2025": f"{PSH}/wp-content/uploads/2026/02/18175039/Pershing-Square-Holdings-Ltd.-2025-Annual-Report.pdf",
    # Dalio / Bridgewater
    "bridgewater_2012_the-all-weather-story": "https://www.bridgewater.com/resources/all-weather-story.pdf",
    # Textbook layer
    "mit15401_2008_fixed-income-securities": f"{MIT}/df418b972d36cd53ae5c375b8af61e53_MIT15_401F08_lec04.pdf",
    "mit15401_2008_equities": f"{MIT}/1aea40b063cad5a335e980ecf30d84b7_MIT15_401F08_lec07.pdf",
    "mit15401_2008_introduction-to-risk-and-return": f"{MIT}/637f2121ff813c0385c42c8f7d376761_MIT15_401F08_lec12.pdf",
    "mit15401_2008_risk-analytics-and-portfolio-theory": f"{MIT}/dd628e151309a7f23962b1a31b9356e5_MIT15_401F08_lec13.pdf",
    "mit15401_2008_the-capm-and-apt": f"{MIT}/411d7d9df37d4d0440b18e17e8cea3a9_MIT15_401F08_lec15.pdf",
    "mit15401_2008_capital-budgeting": f"{MIT}/06b2ce70ad26ae3d3be8d94145495be6_MIT15_401F08_lec18.pdf",
    "mit15401_2008_efficient-markets": f"{MIT}/ce45c66100cf852cb9ac8ce41f931341_MIT15_401F08_lec21.pdf",
    "damodaran_2024_intrinsic-valuation": f"{NYU}/valpacket1spr24.pdf",
    "damodaran_2026_relative-valuation": f"{NYU}/valpacket2spr26.pdf",
}

# Keep only the first N pages (drops financial statements after the letter and
# portfolio review). Trimming from the end leaves page numbers unchanged.
KEEP_PAGES = {"pershing_2025": 25}


def _find_browser() -> str | None:
    for name in ("msedge", "chrome", "chromium", "google-chrome"):
        if found := shutil.which(name):
            return found
    for p in (
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ):
        if Path(p).is_file():
            return p
    return None


def _print_html(url: str, dest: Path) -> None:
    browser = _find_browser()
    if not browser:
        raise RuntimeError("needs Edge or Chrome to print this HTML page")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        subprocess.run(
            [browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
             f"--user-data-dir={profile}", f"--print-to-pdf={dest}", url],
            check=True, capture_output=True, timeout=90,
        )


def _check(path: Path) -> int:
    """Return the page count, or raise if this is not a complete, readable PDF."""
    with open(path, "rb") as f:
        if f.read(4) != b"%PDF":
            raise RuntimeError("the site did not return a PDF")
    with pymupdf.open(path) as doc:
        if not len(doc):
            raise RuntimeError("PDF is damaged or incomplete")
        if sum(len(p.get_text()) for p in doc) < 1000:
            raise RuntimeError("PDF has no readable text")
        return len(doc)


def fetch(stem: str) -> tuple[str, bool]:
    dest, url = CORPUS / f"{stem}.pdf", MANIFEST[stem]
    if dest.exists():
        return f"  HAVE    {stem}", True
    part = CORPUS / f"{stem}.part"
    try:
        if url.endswith(".html"):
            _print_html(url, part)
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
                shutil.copyfileobj(r, f)
        pages = _check(part)
        if stem in KEEP_PAGES:
            with pymupdf.open(part) as doc:
                doc.select(range(min(KEEP_PAGES[stem], len(doc))))
                data = doc.tobytes(garbage=3)
                pages = len(doc)
            part.write_bytes(data)
        part.replace(dest)
        return f"  OK      {stem} ({pages} pages)", True
    except Exception as e:
        part.unlink(missing_ok=True)
        return f"  FAILED  {stem}: {e}", False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    if ap.parse_args().list:
        print("\n".join(f"{k}\n    {v}" for k, v in MANIFEST.items()))
        return
    CORPUS.mkdir(parents=True, exist_ok=True)
    failed = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        for line, good in pool.map(fetch, MANIFEST):
            print(line, flush=True)
            failed += not good
    print(f"Done. {len(MANIFEST) - failed} of {len(MANIFEST)} files available.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
