"""Deterministic local medical entity extraction.

Produces structured facts with confidence scores. This is the LOCAL FALLBACK
used when no external AI provider is configured. It NEVER fabricates values;
anything uncertain is emitted with low confidence + verification_status
'requires_review'. An AI provider (app.ai.provider) may augment this.

Extracts: dates, doctor, hospital, medication name, dosage, frequency, route,
laboratory parameter name/value/unit/reference range, conditions, allergies,
surgery, diagnosis hints. Medication names that look unclear are NOT invented.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

# Common medication suffixes/names to improve precision. Not exhaustive.
_MED_SUFFIX = (
    "mab", "nib", "pril", "sartan", "statin", "olol", "dipine", "azole", "mycin",
    "cillin", "cycline", "prazole", "tidine", "timine", "metasone", "prednis",
    "parin", "xaban", "gliptin", "formin", "tide", "zepam", "zolam", "caine",
)
_KNOWN_MEDS = {
    "paracetamol", "acetaminophen", "ibuprofen", "aspirin", "amoxicillin", "metformin",
    "atorvastatin", "amlodipine", "omeprazole", "pantoprazole", "azithromycin",
    "cetirizine", "loratadine", "levothyroxine", "insulin", "salbutamol", "albuterol",
    "losartan", "telmisartan", "hydrochlorothiazide", "clopidogrel", "warfarin",
    "diclofenac", "naproxen", "prednisolone", "prednisone", "dexamethasone",
    "amoxiclav", "augmentin", "ciprofloxacin", "doxycycline", "metronidazole",
    "calcium", "vitamin d", "vitamin b12", "folic acid", "iron", "potassium",
}

_LAB_PARAMS = [
    "haemoglobin", "hemoglobin", "hb", "wbc", "rbc", "platelets", "platelet count",
    "glucose", "fasting glucose", "random glucose", "hba1c", "glycated hemoglobin",
    "creatinine", "urea", "bun", "sodium", "potassium", "chloride", "calcium",
    "alt", "ast", "sgpt", "sgot", "alkaline phosphatase", "alp", "bilirubin",
    "total bilirubin", "direct bilirubin", "albumin", "total protein", "globulin",
    "cholesterol", "total cholesterol", "ldl", "hdl", "triglycerides", "tsh", "t3", "t4",
    "free t4", "ft4", "crp", "esr", "uric acid", "ferritin", "vitamin b12", "vitamin d",
    "tlc", "neutrophils", "lymphocytes", "eosinophils", "monocytes", "basophils",
    "mcv", "mch", "mchc", "rdw", "pcv", "hematocrit", "prothrombin time", "pt", "aptt", "inr",
    "hbsag", "hcv", "hiv", "psa", "ck-mb", "troponin", "ldh", "amylase", "lipase",
]

_FREQUENCY_PATTERNS = [
    (r"\b(od|once daily|once a day|qd|daily|every day)\b", "once daily"),
    (r"\b(bd|bid|twice daily|twice a day|two times a day)\b", "twice daily"),
    (r"\b(tds|tid|three times daily|three times a day|thrice daily)\b", "three times daily"),
    (r"\b(qid|four times daily|four times a day)\b", "four times daily"),
    (r"\b(hs|at bedtime|nightly|once at night|qhs)\b", "at bedtime"),
    (r"\b(sos|as needed|prn|when required|if needed)\b", "as needed"),
    (r"\b(weekly|once a week|every week)\b", "weekly"),
    (r"\b(monthly|once a month|every month)\b", "monthly"),
    (r"\bevery\s+(\d+)\s+hours?\b", None),
]

_ROUTES = [r"\b(oral|orally|po)\b", r"\b(iv|intravenous)\b", r"\b(im|intramuscular)\b",
           r"\b(sc|subcutaneous)\b", r"\b(topical)\b", r"\b(inhaled|inhalation)\b", r"\b(sublingual|sl)\b"]

_DATE_PATTERNS = [
    r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b",                       # ISO
    r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b",           # DD/MM/YYYY or MM/DD/YYYY
    r"\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{2,4})\b",  # 12 Jan 2024
    r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2}),?\s+(\d{4})\b",  # Jan 12, 2024
]

_MONTHS = {m.lower(): i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}

_DOSAGE_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(mg|mcg|µg|ug|g|ml|mL|units?|iu|IU|mmol|meq|mEq|%|puffs?|drops?|tablet|tablets|cap|capsule)\b",
    re.IGNORECASE,
)


@dataclass
class ExtractedEntity:
    fact_type: str
    field_name: str
    value: dict
    raw_value: str
    confidence: float
    original_text: str
    page: int | None = None
    evidence_location: str = ""


@dataclass
class ExtractionResult:
    facts: list[ExtractedEntity] = field(default_factory=list)
    detected_date: date | None = None
    detected_doctor: str | None = None
    detected_hospital: str | None = None
    overall_confidence: float = 0.0
    warnings: list[str] = field(default_factory=list)


def _try_parse_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def extract_dates(text: str) -> list[tuple[date, str]]:
    found: list[tuple[date, str]] = []
    for m in re.finditer(_DATE_PATTERNS[0], text):
        d = _try_parse_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d:
            found.append((d, m.group(0)))
    for m in re.finditer(_DATE_PATTERNS[1], text):
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y = y + 2000 if y < 100 else y
        # Heuristic: assume DD/MM/YYYY (common internationally); fall back to MM/DD.
        d = _try_parse_date(y, b, a) or _try_parse_date(y, a, b)
        if d:
            found.append((d, m.group(0)))
    for m in re.finditer(_DATE_PATTERNS[2], text, re.IGNORECASE):
        d = _try_parse_date(int(m.group(3)) + (2000 if int(m.group(3)) < 100 else 0), _MONTHS[m.group(2)[:3].lower()], int(m.group(1)))
        if d:
            found.append((d, m.group(0)))
    for m in re.finditer(_DATE_PATTERNS[3], text, re.IGNORECASE):
        d = _try_parse_date(int(m.group(3)), _MONTHS[m.group(1)[:3].lower()], int(m.group(2)))
        if d:
            found.append((d, m.group(0)))
    return found


def extract_medications(text: str) -> list[ExtractedEntity]:
    ents: list[ExtractedEntity] = []
    lines = text.splitlines()
    for idx, line in enumerate(lines, start=1):
        low = line.lower()
        is_rx_context = any(k in low for k in ("tab", "tablet", "cap", "capsule", "syrup", "inj", "injection", "mg", "ml", "prescription", "rx", "take", "tds", "od", "bd", "daily"))
        for med in _KNOWN_MEDS:
            if re.search(r"\b" + re.escape(med) + r"\b", low):
                dosage = _DOSAGE_RE.search(line)
                freq = _detect_frequency(line)
                route = _detect_route(line)
                conf = 0.75 if is_rx_context else 0.55
                ents.append(ExtractedEntity(
                    fact_type="medication",
                    field_name="name",
                    value={
                        "name": med,
                        "dosage": dosage.group(0) if dosage else "",
                        "frequency": freq,
                        "route": route,
                        "raw_line": line.strip()[:300],
                    },
                    raw_value=med,
                    confidence=conf,
                    original_text=line.strip()[:300],
                    evidence_location=f"line {idx}",
                ))
    return ents


def _detect_frequency(line: str) -> str:
    low = line.lower()
    for pat, norm in _FREQUENCY_PATTERNS:
        m = re.search(pat, low)
        if m:
            if norm is None:
                return f"every {m.group(1)} hours"
            return norm
    return ""


def _detect_route(line: str) -> str:
    low = line.lower()
    for pat in _ROUTES:
        m = re.search(pat, low)
        if m:
            return m.group(1)
    return ""


def extract_labs(text: str) -> list[ExtractedEntity]:
    ents: list[ExtractedEntity] = []
    lines = text.splitlines()
    for idx, line in enumerate(lines, start=1):
        low = line.lower()
        for param in sorted(_LAB_PARAMS, key=len, reverse=True):
            if re.search(r"\b" + re.escape(param) + r"\b", low):
                # find numeric value + unit after the param name
                tail = line[low.find(param) + len(param):]
                m = re.search(r"[:\-=]?\s*([<>]?\s*\d+(?:\.\d+)?)\s*([a-zA-Zµ/%]+(?:/[a-zA-Z]+)?)?", tail)
                value = m.group(1).strip() if m else ""
                unit = (m.group(2) or "").strip() if m else ""
                # reference range
                rr = re.search(r"\(?\s*(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)\s*\)?", tail)
                ref_low = rr.group(1) if rr else None
                ref_high = rr.group(2) if rr else None
                if not value:
                    continue
                ents.append(ExtractedEntity(
                    fact_type="lab_result",
                    field_name=param,
                    value={
                        "test_name": param,
                        "value": value,
                        "unit": unit,
                        "reference_range_low": ref_low,
                        "reference_range_high": ref_high,
                        "raw_line": line.strip()[:300],
                    },
                    raw_value=value + (" " + unit if unit else ""),
                    confidence=0.6,
                    original_text=line.strip()[:300],
                    evidence_location=f"line {idx}",
                ))
                break  # one param per line
    return ents


def extract_doctor(text: str) -> str | None:
    patterns = [
        r"\bDr\.?\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,3})",
        r"\bDoctor\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,3})",
        r"\bConsulting\s+(?:Physician|Doctor)[:\s]+([A-Z][a-zA-Z .]+)",
        r"\bPhysician[:\s]+([A-Z][a-zA-Z .]+)",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            return m.group(1).strip().rstrip(".,")
    return None


def extract_hospital(text: str) -> str | None:
    patterns = [
        r"\b([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,4}\s+(?:Hospital|Clinic|Medical Cent(?:er|re)|Nursing Home|Health Cent(?:er|re)))\b",
        r"\bHospital[:\s]+([A-Z][a-zA-Z .]+)",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            return (m.group(1) if m.lastindex else m.group(0)).strip().rstrip(".,")
    return None


def extract_allergies(text: str) -> list[ExtractedEntity]:
    ents: list[ExtractedEntity] = []
    for m in re.finditer(r"(?i)\ballerg(?:y|ic|ies)\b[^\n.]*", text):
        snippet = m.group(0).strip()
        ents.append(ExtractedEntity(
            fact_type="allergy", field_name="allergen",
            value={"text": snippet}, raw_value=snippet, confidence=0.5,
            original_text=snippet, evidence_location="allergy section",
        ))
    for m in re.finditer(r"(?i)\bno known (?:drug |food )?allergies\b|\bnkda\b", text):
        ents.append(ExtractedEntity(
            fact_type="allergy", field_name="no_known_allergies",
            value={"text": m.group(0)}, raw_value=m.group(0), confidence=0.6,
            original_text=m.group(0), evidence_location="allergy section",
        ))
    return ents


def extract_surgeries(text: str) -> list[ExtractedEntity]:
    ents: list[ExtractedEntity] = []
    for m in re.finditer(r"(?i)\b(?:surgery|surgical|operation|post[\s-]?op|excision|appendectomy|cholecystectomy|cesarean|c-section|hysterectomy)\b[^\n.]*", text):
        ents.append(ExtractedEntity(
            fact_type="surgery", field_name="procedure",
            value={"text": m.group(0).strip()}, raw_value=m.group(0).strip(), confidence=0.5,
            original_text=m.group(0).strip(), evidence_location="procedure mention",
        ))
    return ents


def extract_conditions(text: str) -> list[ExtractedEntity]:
    known = [
        "diabetes", "hypertension", "asthma", "copd", "hypothyroidism", "hyperthyroidism",
        "anaemia", "anemia", "migraine", "epilepsy", "coronary artery disease", "heart failure",
        "chronic kidney disease", "kidney disease", "dyslipidaemia", "dyslipidemia", "obesity",
        "depression", "anxiety", "osteoarthritis", "rheumatoid arthritis", "tuberculosis",
    ]
    ents: list[ExtractedEntity] = []
    low = text.lower()
    for cond in known:
        if re.search(r"\b" + re.escape(cond) + r"\b", low):
            ents.append(ExtractedEntity(
                fact_type="condition", field_name="name",
                value={"name": cond}, raw_value=cond, confidence=0.55,
                original_text=cond, evidence_location="text mention",
            ))
    return ents


def extract_medical_entities(text: str, *, page: int | None = None) -> ExtractionResult:
    """Run all extractors. Confidence is conservative; nothing is marked verified."""
    result = ExtractionResult()
    if not text or not text.strip():
        result.warnings.append("No text available for extraction.")
        result.overall_confidence = 0.0
        return result

    text_norm = text.replace("\x00", " ")

    # dates
    dates = extract_dates(text_norm)
    if dates:
        dates.sort(key=lambda t: t[0])
        result.detected_date = dates[0][0]
        for d, raw in dates[:10]:
            result.facts.append(ExtractedEntity(
                fact_type="date", field_name="document_date",
                value={"date": d.isoformat()}, raw_value=raw, confidence=0.7,
                original_text=raw, page=page, evidence_location="date mention",
            ))
    else:
        result.warnings.append("No date could be extracted; missing-date conflict may apply.")

    result.detected_doctor = extract_doctor(text_norm)
    result.detected_hospital = extract_hospital(text_norm)

    if result.detected_doctor:
        result.facts.append(ExtractedEntity(
            fact_type="doctor", field_name="name", value={"name": result.detected_doctor},
            raw_value=result.detected_doctor, confidence=0.6, original_text=result.detected_doctor,
            page=page, evidence_location="provider field",
        ))
    if result.detected_hospital:
        result.facts.append(ExtractedEntity(
            fact_type="hospital", field_name="name", value={"name": result.detected_hospital},
            raw_value=result.detected_hospital, confidence=0.55, original_text=result.detected_hospital,
            page=page, evidence_location="hospital field",
        ))

    meds = extract_medications(text_norm)
    labs = extract_labs(text_norm)
    allergies = extract_allergies(text_norm)
    surgeries = extract_surgeries(text_norm)
    conditions = extract_conditions(text_norm)
    for e in meds + labs + allergies + surgeries + conditions:
        e.page = page
        result.facts.append(e)

    if meds and not any(_DOSAGE_RE.search(m.original_text) for m in meds):
        result.warnings.append("Medication detected but dosage not found; requires review. Never invent dosage.")
    if not meds and not labs:
        result.warnings.append("No medication or laboratory facts extracted.")

    # overall confidence = mean of facts, conservatively scaled
    if result.facts:
        result.overall_confidence = round(sum(f.confidence for f in result.facts) / len(result.facts) * 0.9, 3)
    return result
