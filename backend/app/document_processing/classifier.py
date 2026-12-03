"""Rule-based document classifier with confidence scoring.

Deterministic local fallback. An AI provider can be layered on top (see
app.ai.provider) but classification here never fabricates content.
"""
from __future__ import annotations

import re

PATTERNS: list[tuple[str, list[str]]] = [
    ("prescription", [r"\bprescription\b", r"\brx\b", r"\btablet\b", r"\btab\b", r"\bcap\b", r"\bcapsule\b", r"\bmg\b", r"\bml\b.*\bdaily\b", r"\bsig\b", r"\bdispense\b", r"\brefill\b", r"\btake\s+\d"]),
    ("lab_report", [r"\blab\b", r"\bhaemoglobin\b", r"\bhemoglobin\b", r"\bglucose\b", r"\bhba1c\b", r"\bcreatinine\b", r"\breference range\b", r"\bresult\b.*\bunit\b", r"\bspecimen\b", r"\bserum\b", r"\burine\b", r"\bcbc\b", r"\blipid\b", r"\btsh\b", r"\bwbc\b", r"\brbc\b"]),
    ("discharge_summary", [r"\bdischarge summary\b", r"\bdischarged\b", r"\bhospital course\b", r"\badmission\b.*\bdischarge\b", r"\bfollow[\s-]?up\b.*\bdischarge\b"]),
    ("consultation_note", [r"\bconsultation\b", r"\bclinical note\b", r"\bassessment\b.*\bplan\b", r"\bsubjective\b", r"\bobjective\b", r"\bsoap\b", r"\bchief complaint\b"]),
    ("medical_certificate", [r"\bmedical certificate\b", r"\bcertify\b", r"\bfit for\b", r"\bsick leave\b", r"\bmedical fitness\b"]),
    ("diagnostic_report", [r"\bradiology\b", r"\bx[\s-]?ray\b", r"\bmri\b", r"\bct scan\b", r"\bultrasound\b", r"\bsonography\b", r"\bimaging\b", r"\becg\b", r"\becho\b"]),
    ("imaging_report", [r"\bx[\s-]?ray\b", r"\bmri\b", r"\bct\b", r"\bultrasound\b", r"\bradiograph\b"]),
    ("vaccination_record", [r"\bvaccin", r"\bimmuni", r"\bbooster\b", r"\bimmunization\b"]),
    ("hospital_admission", [r"\badmission\b", r"\binpatient\b", r"\bward\b", r"\bipd\b"]),
]

FILENAME_HINTS = [
    ("prescription", ["rx", "prescription", "prescribe", "medicine", "medication"]),
    ("lab_report", ["lab", "cbc", "blood", "lipid", "hba1c", "report", "pathology"]),
    ("discharge_summary", ["discharge"]),
    ("medical_certificate", ["certificate", "cert"]),
    ("diagnostic_report", ["xray", "x-ray", "mri", "ct", "scan", "radiology", "ecg"]),
    ("vaccination_record", ["vaccine", "vaccination", "immunization"]),
]


def classify_document(text: str, filename: str = "") -> tuple[str, float]:
    """Return (doc_type, confidence in [0,1])."""
    hay = (text or "").lower()
    fname = (filename or "").lower()
    scores: dict[str, float] = {}

    for dtype, patterns in PATTERNS:
        score = 0.0
        for pat in patterns:
            n = len(re.findall(pat, hay))
            if n:
                score += min(n, 3) * 1.0
        if score:
            scores[dtype] = scores.get(dtype, 0.0) + score

    for dtype, hints in FILENAME_HINTS:
        for h in hints:
            if h in fname:
                scores[dtype] = scores.get(dtype, 0.0) + 1.5

    if not scores:
        if len(hay) < 15:
            return "unknown", 0.1
        return "other", 0.25

    best = max(scores.items(), key=lambda kv: kv[1])
    total = sum(scores.values()) or 1.0
    confidence = min(0.95, best[1] / total * 0.6 + min(best[1] / 6.0, 0.4))
    return best[0], round(confidence, 3)
