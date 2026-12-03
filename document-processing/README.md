# document-processing

Medical document processing pipeline.

**Implementation lives in `backend/app/document_processing/` + `backend/app/services/documents.py`.**

Pipeline: validate → securely store original → OCR → classify → extract entities → structured facts (provenance) → timeline → relationships → integrity checks → human verification queue.

- `ocr.py` — OCR engine adapters. `OCR_ENGINE=auto|tesseract|paddle|local`. Order: embedded PDF text → Tesseract (if binary) → PaddleOCR (if installed) → **honest local fallback (no fabricated text, low confidence, human review)**.
- `classifier.py` — document type classification with confidence.
- `extractor.py` — medication/dosage/frequency/route, lab parameter/value/unit/reference, dates, doctor, hospital, allergy, surgery, condition extraction. Conservative confidence; never invents.
- `storage.py` — secure file storage; type+size+content-sniff validation; `.pdf/.jpg/.jpeg/.png`; original preserved; random names; access-controlled.
- `service` integrity — duplicate (SHA-256), conflict detection. See `backend/app/services/integrity.py`.

## OCR configuration

```
OCR_ENGINE=auto
TESSERACT_CMD=tesseract      # system Tesseract binary
OCR_LANGUAGES=eng
# optional: pip install pytesseract paddleocr   (+ Tesseract binary for tesseract)
```

No OCR engine required for text-based PDFs. Scanned images without an engine are **not** silently treated as verified; they're flagged `needs_review`.
