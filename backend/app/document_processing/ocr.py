"""OCR engine adapters (real, offline-capable).

Order (OCR_ENGINE=auto):
  1. Embedded text extraction for PDFs (no OCR needed).
  2. Scanned PDF pages rasterised locally with pypdfium2 (no system binary).
  3. Image OCR engines, in order of zero-setup reliability:
       RapidOCR (ONNX, models bundled with the pip package)
       EasyOCR  (PyTorch, downloads recognition models on first use)
       Tesseract (requires the `tesseract` binary + pytesseract)
       PaddleOCR (requires paddlepaddle + paddleocr)
  4. Honest local fallback: NO fabricated text. Returns empty text with low
     confidence and flags the document for human review.

The engine used is recorded on the document. Low-confidence or empty extraction
is NEVER silently treated as verified. Nothing is invented when OCR fails.
"""
from __future__ import annotations

import importlib.util
import io
import shutil
import threading
from dataclasses import dataclass

from app.core.config import settings

_LOCK = threading.Lock()
_ENGINE_CACHE: dict[str, object] = {}


@dataclass
class OCRResult:
    text: str
    confidence: float
    engine: str
    page_count: int
    needs_review: bool
    notes: str = ""


# --------------------------------------------------------------------------- #
# Capability probing (no model loading, safe to call from status endpoints)
# --------------------------------------------------------------------------- #
def _has(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except Exception:
        return False


def _tesseract_available() -> bool:
    try:
        return shutil.which(settings.TESSERACT_CMD) is not None and _has("pytesseract")
    except Exception:
        return False


def ocr_capabilities() -> dict:
    rapid = _has("rapidocr_onnxruntime") or _has("rapidocr")
    easy = _has("easyocr")
    paddle = _has("paddleocr")
    pdfium = _has("pypdfium2")
    return {
        "pdf_text_extraction": _has("pypdf"),
        "pdf_rasteriser": pdfium,
        "rapidocr": rapid,
        "easyocr": easy,
        "tesseract": _tesseract_available(),
        "paddleocr": paddle,
        "configured_engine": settings.OCR_ENGINE,
        "any_image_engine": rapid or easy or paddle or _tesseract_available(),
        "languages": settings.OCR_LANGUAGES,
    }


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


# --------------------------------------------------------------------------- #
# PDF rasterisation (pypdfium2 ships wheels for Windows/macOS/Linux)
# --------------------------------------------------------------------------- #
def _pdf_pages_as_images(data: bytes) -> list:
    try:
        import pypdfium2 as pdfium  # type: ignore

        pdf = pdfium.PdfDocument(data)
        pages = min(len(pdf), max(1, settings.PDF_OCR_MAX_PAGES))
        scale = max(1.0, settings.PDF_OCR_DPI / 72.0)
        images = []
        for index in range(pages):
            page = pdf[index]
            bitmap = page.render(scale=scale)
            images.append(bitmap.to_pil().convert("RGB"))
        return images
    except Exception:
        return []


# --------------------------------------------------------------------------- #
# Image engines
# --------------------------------------------------------------------------- #
def _rapidocr_engine():
    """Return (engine, variant) for either RapidOCR package generation."""
    with _LOCK:
        if "rapidocr" in _ENGINE_CACHE:
            return _ENGINE_CACHE["rapidocr"]
        engine = None
        variant = ""
        try:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore

            engine, variant = RapidOCR(), "rapidocr_onnxruntime"
        except Exception:
            try:
                from rapidocr import RapidOCR  # type: ignore

                engine, variant = RapidOCR(), "rapidocr"
            except Exception:
                engine, variant = None, ""
        _ENGINE_CACHE["rapidocr"] = (engine, variant)
        _ENGINE_CACHE["rapidocr_failed"] = engine is None
        return _ENGINE_CACHE["rapidocr"]


def _rapidocr_read(image) -> tuple[str, float]:
    engine, variant = _rapidocr_engine()
    if engine is None:
        return "", 0.0
    try:
        import numpy as np  # type: ignore

        array = np.array(image)
        output = engine(array)
        items: list = []
        # Legacy rapidocr_onnxruntime: (result, elapse) with [box, text, score]
        if isinstance(output, tuple):
            items = output[0] or []
        elif getattr(output, "txts", None) is not None:
            items = list(zip(output.txts, output.scores or []))
        else:
            items = output or []

        lines: list[str] = []
        scores: list[float] = []
        for item in items:
            if isinstance(item, dict):
                text = str(item.get("txt") or item.get("text") or "")
                score = float(item.get("score") or item.get("confidence") or 0.0)
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                if isinstance(item[0], str):
                    text, score = item[0], float(item[1] or 0.0)
                else:
                    text, score = str(item[1]), float(item[2] if len(item) > 2 else 0.0)
            else:
                continue
            if text.strip():
                lines.append(text.strip())
                scores.append(max(0.0, min(1.0, score)))
        if not lines:
            return "", 0.0
        return "\n".join(lines), sum(scores) / len(scores)
    except Exception:
        return "", 0.0


_EASYOCR_SUPPORTED = {"en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "ne", "ur", "ar", "fr", "de", "es"}


def _easyocr_reader():
    with _LOCK:
        if "easyocr" in _ENGINE_CACHE:
            return _ENGINE_CACHE["easyocr"]
        reader = None
        try:
            import easyocr  # type: ignore

            langs = [c.strip() for c in settings.OCR_EASYOCR_LANGUAGES.split(",") if c.strip()]
            langs = [c for c in langs if c in _EASYOCR_SUPPORTED] or ["en"]
            try:
                reader = easyocr.Reader(langs, gpu=False, verbose=False)
            except Exception:
                reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        except Exception:
            reader = None
        _ENGINE_CACHE["easyocr"] = reader
        return reader


def _easyocr_read(image) -> tuple[str, float]:
    reader = _easyocr_reader()
    if reader is None:
        return "", 0.0
    try:
        import numpy as np  # type: ignore

        results = reader.readtext(np.array(image))
        lines: list[str] = []
        scores: list[float] = []
        for _box, text, score in results:
            if str(text).strip():
                lines.append(str(text).strip())
                scores.append(max(0.0, min(1.0, float(score))))
        if not lines:
            return "", 0.0
        return "\n".join(lines), sum(scores) / len(scores)
    except Exception:
        return "", 0.0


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

        with _LOCK:
            ocr = _ENGINE_CACHE.get("paddle")
            if ocr is None:
                ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
                _ENGINE_CACHE["paddle"] = ocr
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


def _best_image_reader(engine: str):
    """Return a callable (image) -> (text, confidence) for the best engine."""
    if engine in ("auto", "rapidocr") and (_has("rapidocr_onnxruntime") or _has("rapidocr")):
        engine_obj, variant = _rapidocr_engine()
        if engine_obj is not None:
            return _rapidocr_read, variant
    if engine in ("auto", "easyocr") and _has("easyocr"):
        if _easyocr_reader() is not None:
            return _easyocr_read, "easyocr"
    if engine in ("auto", "tesseract") and _tesseract_available():
        def _tess(image):
            buf = io.BytesIO()
            image.save(buf, format="PNG")
            return _ocr_image_tesseract(buf.getvalue())

        return _tess, "tesseract"
    if engine in ("auto", "paddle") and _has("paddleocr"):
        def _paddle(image):
            buf = io.BytesIO()
            image.save(buf, format="PNG")
            return _ocr_image_paddle(buf.getvalue())

        return _paddle, "paddle"
    return None, ""


def run_ocr(data: bytes, mime_type: str, engine: str | None = None) -> OCRResult:
    engine = (engine or settings.OCR_ENGINE or "auto").lower()

    # 1) PDF: embedded text first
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

        # 2) Scanned PDF: rasterise locally and OCR each page
        images = _pdf_pages_as_images(data)
        reader, engine_name = _best_image_reader(engine)
        if images and reader is not None:
            chunks: list[str] = []
            confs: list[float] = []
            for image in images:
                page_text, page_conf = reader(image)
                if page_text:
                    chunks.append(page_text)
                    confs.append(page_conf)
            combined = "\n\n".join(chunks).strip()
            if combined:
                conf = sum(confs) / len(confs)
                return OCRResult(
                    text=combined,
                    confidence=conf,
                    engine=f"{engine_name}_pdf",
                    page_count=max(pages, len(images)),
                    needs_review=conf < 0.6,
                    notes=f"Scanned PDF rasterised locally and OCR'd with {engine_name}.",
                )

        return OCRResult(
            text=text,
            confidence=0.2 if text else 0.0,
            engine="local_fallback",
            page_count=pages,
            needs_review=True,
            notes=(
                "Scanned PDF has little/no embedded text and no OCR engine is installed. "
                "Install the local OCR extra (rapidocr-onnxruntime + pypdfium2) or provide a text-based PDF. "
                "No text was fabricated; human review required."
            ),
        )

    # 3) Images
    if not mime_type.startswith("image/"):
        return OCRResult("", 0.0, "local_fallback", 1, True,
                         f"Unsupported MIME type '{mime_type}' for OCR. Human review required.")

    try:
        from PIL import Image

        image = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:
        return OCRResult("", 0.0, "local_fallback", 1, True,
                         "Image could not be decoded. No text was fabricated. Human review required.")

    reader, engine_name = _best_image_reader(engine)
    if reader is not None:
        try:
            text, conf = reader(image)
            if text:
                return OCRResult(text, conf, engine_name, 1, conf < 0.6, f"{engine_name} OCR (local).")
        except Exception:
            pass

    return OCRResult(
        text="",
        confidence=0.0,
        engine="local_fallback",
        page_count=1,
        needs_review=True,
        notes=(
            "No OCR engine is available for image text extraction. Install the local OCR extra "
            "(pip install -r backend/requirements-ocr.txt) or upload a text-based PDF. "
            "No text was fabricated. Human review is required."
        ),
    )
