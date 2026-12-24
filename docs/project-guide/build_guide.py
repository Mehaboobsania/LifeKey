"""Build the LIFEKEY plain-language project guide PDF.

Steps:
  1. Concatenate parts/part_*.html into LIFEKEY-Project-Guide.html
  2. Render with headless Chrome (or Edge) to a raw A4 PDF
  3. Stamp a footer with page numbers on every page except the cover
  4. Write the final PDF (default: docs/LIFEKEY-Project-Guide.pdf)

Usage:
    python docs/project-guide/build_guide.py [--out PATH]
"""
from __future__ import annotations

import argparse
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DEFAULT_OUT = ROOT / "docs" / "LIFEKEY-Project-Guide.pdf"

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
    shutil.which("chromium-browser") or "",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_browser() -> str:
    for c in CHROME_CANDIDATES:
        if c and Path(c).exists():
            return c
    raise SystemExit("No Chrome/Edge browser found. Install one or pass --browser PATH.")


def merge_parts() -> Path:
    parts = sorted(HERE.joinpath("parts").glob("part_*.html"))
    if not parts:
        raise SystemExit("No parts found in docs/project-guide/parts")
    html = "\n".join(p.read_text(encoding="utf-8") for p in parts)
    out = HERE / "LIFEKEY-Project-Guide.html"
    out.write_text(html, encoding="utf-8")
    return out


def render_pdf(browser: str, html: Path, raw_pdf: Path) -> None:
    profile = Path(tempfile.mkdtemp(prefix="lifekey-guide-chrome-"))
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-extensions",
        "--no-first-run",
        "--no-default-browser-check",
        "--no-pdf-header-footer",
        f"--user-data-dir={profile}",
        "--virtual-time-budget=8000",
        f"--print-to-pdf={raw_pdf}",
        html.as_uri(),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if not raw_pdf.exists() or raw_pdf.stat().st_size < 10_000:
            sys.stderr.write(res.stdout + "\n" + res.stderr + "\n")
            raise SystemExit("Browser did not produce a PDF.")
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def stamp_footer(raw_pdf: Path, final_pdf: Path) -> int:
    from pypdf import PdfReader, PdfWriter
    from reportlab.lib.colors import HexColor
    from reportlab.pdfgen import canvas

    reader = PdfReader(str(raw_pdf))
    total = len(reader.pages)
    writer = PdfWriter()

    import re as _re

    def _norm(s: str) -> str:
        return _re.sub(r"\s+", " ", s or "").strip().lower()

    # Read the raw pages' text BEFORE stamping footers so headings are easy to find.
    page_texts = [_norm(pg.extract_text() or "") for pg in reader.pages]

    grey = HexColor("#7d87a0")
    line = HexColor("#e0dcf2")
    brand = HexColor("#5b46c9")

    for idx, page in enumerate(reader.pages):
        if idx > 0:  # leave the cover clean
            w = float(page.mediabox.width)
            h = float(page.mediabox.height)
            buf = io.BytesIO()
            c = canvas.Canvas(buf, pagesize=(w, h))
            left = 13 * 72 / 25.4
            right = w - left
            y_line = 33.0
            y_text = 23.5
            c.setStrokeColor(line)
            c.setLineWidth(0.5)
            c.line(left, y_line, right, y_line)
            c.setFont("Helvetica-Bold", 7.0)
            c.setFillColor(brand)
            c.drawString(left, y_text, "LIFEKEY")
            c.setFont("Helvetica", 7.0)
            c.setFillColor(grey)
            c.drawString(left + 31, y_text, "Complete Project Guide in Plain Language  ·  Release 1297b5a  ·  Synthetic demo data only")
            c.drawRightString(right, y_text, f"Page {idx + 1} of {total}")
            c.save()
            buf.seek(0)
            overlay = PdfReader(buf).pages[0]
            page.merge_page(overlay)
        writer.add_page(page)

    writer.add_metadata({
        "/Title": "LIFEKEY — The Complete Project Guide in Plain Language",
        "/Author": "LIFEKEY project",
        "/Subject": "Plain-language guide to LIFEKEY: architecture, components, AI models, data, workflows, security and honest limitations",
        "/Keywords": "LIFEKEY, digital health, medical memory, architecture, AI models, RAG, OCR, translation, emergency access",
        "/Creator": "docs/project-guide/build_guide.py",
    })

    # Bookmarks for the 16 sections (skip cover + contents when searching).
    section_titles = [
        "LIFEKEY in one page",
        "Who uses it, and what they can do",
        "The journey of one medical record",
        "How the system is put together",
        "Map of the project folders",
        "The AI models and engines",
        "The data: demo dataset and runtime data",
        "Training: the honest answer",
        "Every component in detail",
        "Features explained simply",
        "Security, privacy and safety",
        "Running and publishing the app",
        "How quality is checked",
        "Honest limits and roadmap",
        "Plain-language glossary",
        "Quick reference sheet",
    ]
    used: set[int] = set()
    for title in section_titles:
        needle = _norm(title)
        target = None
        for i in range(2, total):  # pages 1-2 are the cover and contents
            if i in used:
                continue
            if needle in page_texts[i]:
                target = i
                break
        if target is not None:
            used.add(target)
            writer.add_outline_item(title, target)
    final_pdf.parent.mkdir(parents=True, exist_ok=True)
    with open(final_pdf, "wb") as fh:
        writer.write(fh)
    return total


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--browser", default="")
    ap.add_argument("--no-stamp", action="store_true", help="Skip footer stamping (raw browser output)")
    ap.add_argument("--html-only", action="store_true", help="Only merge HTML parts; do not render")
    args = ap.parse_args()

    html = merge_parts()
    print(f"Merged HTML: {html} ({html.stat().st_size:,} bytes)")
    if args.html_only:
        return

    browser = args.browser or find_browser()
    out = Path(args.out).resolve()
    with tempfile.TemporaryDirectory(prefix="lifekey-guide-") as td:
        raw = Path(td) / "raw.pdf"
        render_pdf(browser, html, raw)
        if args.no_stamp:
            shutil.copyfile(raw, out)
            from pypdf import PdfReader
            total = len(PdfReader(str(raw)).pages)
        else:
            total = stamp_footer(raw, out)
    print(f"Wrote {out} ({out.stat().st_size:,} bytes, {total} pages)")


if __name__ == "__main__":
    main()
