"""OCR engine adapters.

Order (OCR_ENGINE=auto):
  1. Embedded text extraction for PDFs (no OCR needed).
  2. Tesseract (if the `tesseract` binary is available).
  3. PaddleOCR (if the `paddleocr` package is installed).
  4. Local fallback: NO fabricated text. Returns empty text with low confidence
     and flags the document for human review.

The engine used is recorded on the document. Low-confidence or empty extraction
is NEVER silently treated as verified.
"""
from __future__ import annotations

import io
import shutil
from dataclasses import dataclass

from app.core.config import settings


@dataclass
class OCRResult:
    text: str
    confidence: float
    engine: str
    page_count: int
    needs_review: bool
    notes: str = ""


def _pdf_embedded_text(data: bytes) -> tuple[str, int]:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        pages = len(reader.pages)
        chunks = []
        for page in reader.pages:
            try:
                chunks.append(page.extract_text() or "")
            except Exception:
                chunks.append("")
        return "\n".join(chunks).strip(), pages
    except Exception:
        return "", 1


def _tesseract_available() -> bool:
    return shutil.which(settings.TESSERACT_CMD) is not None


def _ocr_image_tesseract(data: bytes) -> tuple[str, float]:
    try:
        import pytesseract  # type: ignore
        from PIL import Image

        if settings.TESSERACT_CMD:
            pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
        img = Image.open(io.BytesIO(data))
        text = pytesseract.image_to_string(img, lang=settings.OCR_LANGUAGES)
        try:
            tsv = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            confs = [int(c) for c in tsv.get("conf", []) if str(c).lstrip("-").isdigit() and int(c) >= 0]
            conf = (sum(confs) / len(confs) / 100.0) if confs else 0.5
        except Exception:
            conf = 0.5
        return text.strip(), conf
    except Exception:
        return "", 0.0


def _ocr_image_paddle(data: bytes) -> tuple[str, float]:
    try:
        from paddleocr import PaddleOCR  # type: ignore

        ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        import numpy as np  # type: ignore
        from PIL import Image

        img = Image.open(io.BytesIO(data)).convert("RGB")
        arr = np.array(img)
        result = ocr.ocr(arr, cls=True)
        lines = []
        confs = []
        for page in result or []:
            for entry in page or []:
                if len(entry) >= 2:
                    lines.append(entry[1][0])
                    confs.append(float(entry[1][1]))
        conf = (sum(confs) / len(confs)) if confs else 0.5
        return "\n".join(lines).strip(), conf
    except Exception:
        return "", 0.0


def run_ocr(data: bytes, mime_type: str, engine: str | None = None) -> OCRResult:
    engine = engine or settings.OCR_ENGINE
    chosen = engine

    # 1) PDF embedded text
    if mime_type == "application/pdf":
        text, pages = _pdf_embedded_text(data)
        if text and len(text) > 20:
            return OCRResult(
                text=text,
                confidence=0.9,
                engine="pdf_text_extract",
                page_count=pages,
                needs_review=False,
                notes="Text extracted directly from PDF (no OCR required).",
            )
        # scanned PDF: try OCR on rendered pages if tools available, else fallback
        # (no PDF rasteriser dependency; honest fallback)
        if engine == "local":
            return OCRResult("", 0.0, "local_fallback", pages, True, "Scanned PDF without embedded text; no OCR engine available. Human review required.")
        # attempt image OCR on... we cannot rasterise without a renderer; fall through
        return OCRResult(
            text=text,
            confidence=0.2 if text else 0.0,
            engine="local_fallback" if not _tesseract_available() else "pdf_text_extract",
            page_count=pages,
            needs_review=True,
            notes="Scanned PDF has little/no embedded text. Configure Tesseract/PaddleOCR or provide a text-based PDF. Human review required.",
        )

    # 2) Image OCR
    want_tess = engine in ("auto", "tesseract")
    want_paddle = engine in ("auto", "paddle")

    if want_tess and _tesseract_available():
        try:
            import pytesseract  # noqa: F401

            text, conf = _ocr_image_tesseract(data)
            if text:
                return OCRResult(text, conf, "tesseract", 1, conf < 0.6, "Tesseract OCR.")
        except Exception:
            pass

    if want_paddle:
        text, conf = _ocr_image_paddle(data)
        if text:
            return OCRResult(text, conf, "paddle", 1, conf < 0.6, "PaddleOCR.")

    # 3) Honest local fallback — no fabricated text.
    return OCRResult(
        text="",
        confidence=0.0,
        engine="local_fallback",
        page_count=1,
        needs_review=True,
        notes=(
            "No OCR engine available for image text extraction (Tesseract binary / PaddleOCR not installed) "
            "and no embedded text. No text was fabricated. Human review is required."
        ),
    )
