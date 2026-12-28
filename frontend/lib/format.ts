// Human-friendly labels for documents, extracted facts and integrations.
// Nothing patient-facing should show raw JSON keys or enum codes.

export function pretty(v: string | null | undefined): string {
  const s = String(v ?? "").replace(/[_-]+/g, " ").trim();
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : "";
}

export function pct(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return "—";
  return `${Math.round(Number(n) * 100)}%`;
}

export function formatBytes(n: number | null | undefined): string {
  const bytes = Number(n || 0);
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${bytes} B`;
}

export function prettyDate(iso?: string | null): string {
  if (!iso) return "";
  const d = new Date(iso.length <= 10 ? `${iso}T00:00:00` : iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

const DOC_TYPES: Record<string, string> = {
  lab_report: "Lab report",
  diagnostic_report: "Diagnostic report",
  prescription: "Prescription",
  discharge_summary: "Discharge summary",
  op_consultation: "Consultation notes",
  imaging_report: "Imaging / scan report",
  vaccination_record: "Vaccination record",
  immunization_record: "Vaccination record",
  medical_certificate: "Medical certificate",
  bill: "Bill / receipt",
  other: "Document",
  unknown: "Document",
};

export function docTypeLabel(t?: string | null): string {
  const k = String(t || "").toLowerCase();
  return DOC_TYPES[k] || pretty(k) || "Document";
}

const OCR_ENGINES: Record<string, string> = {
  pdf_text_extract: "Text read directly from the PDF",
  rapidocr_onnxruntime: "Local image text recognition (RapidOCR)",
  rapidocr_onnxruntime_pdf: "Local text recognition on scanned PDF (RapidOCR)",
  tesseract: "Local image text recognition (Tesseract)",
  tesseract_pdf: "Local text recognition on scanned PDF (Tesseract)",
  local_fallback: "Basic fallback reader",
  local_simulation: "Demo text extractor (simulation)",
};

export function ocrEngineLabel(e?: string | null): string {
  const k = String(e || "").toLowerCase();
  if (!k) return "Not recorded";
  return OCR_ENGINES[k] || pretty(k);
}

const SOURCES: Record<string, string> = {
  uploaded: "Uploaded by you",
  email: "Imported from an email attachment",
  hospital_portal: "Imported from a hospital portal",
  lab: "From a diagnostic lab",
  abdm: "ABDM / ABHA demo connector (optional)",
  patient: "Reported by the patient",
  doctor: "Added by a doctor",
  demo: "Demo data",
};

export function sourceLabel(s?: string | null): string {
  const k = String(s || "").toLowerCase();
  return SOURCES[k] || pretty(k) || "Uploaded";
}

const STATUSES: Record<string, string> = {
  done: "Processed",
  processed: "Processed",
  pending: "Queued",
  queued: "Queued",
  processing: "Processing…",
  failed: "Could not be processed",
  error: "Could not be processed",
  needs_review: "Needs a closer look",
  requires_review: "Needs your review",
  unverified: "Not yet verified",
  verified: "Verified",
  rejected: "Rejected",
  imported_from_authorised_provider: "Imported from an authorised provider",
  extracted_from_document: "Needs your review",
  provider_verified: "Verified by provider",
  patient_reported: "Reported by patient",
  confirmed: "Confirmed",
  draft: "Draft",
};

export function statusLabel(s?: string | null): string {
  const k = String(s || "").toLowerCase();
  return STATUSES[k] || pretty(k) || "Unknown";
}

const FACT_TYPES: Record<string, string> = {
  medication: "Medicine",
  lab_result: "Lab result",
  date: "Date",
  doctor: "Doctor",
  hospital: "Clinic / hospital",
  condition: "Condition",
  allergy: "Allergy",
  surgery: "Surgery / procedure",
};

export function factTypeLabel(t?: string | null): string {
  const k = String(t || "").toLowerCase();
  return FACT_TYPES[k] || pretty(k) || "Item";
}

const LAB_NAMES: Record<string, string> = {
  hb: "Hemoglobin",
  haemoglobin: "Hemoglobin",
  hemoglobin: "Hemoglobin",
  wbc: "WBC count",
  rbc: "RBC count",
  mcv: "MCV",
  mch: "MCH",
  mchc: "MCHC",
  pcv: "PCV",
  rdw: "RDW",
  hba1c: "HbA1c",
  tsh: "TSH",
  hdl: "HDL cholesterol",
  ldl: "LDL cholesterol",
  creatinine: "Creatinine",
  platelets: "Platelets",
  platelet: "Platelets",
};

export function labName(name?: string | null): string {
  const raw = String(name || "").trim();
  const k = raw.toLowerCase();
  if (LAB_NAMES[k]) return LAB_NAMES[k];
  if (!raw) return "Test";
  if (raw.length <= 5 && raw === raw.toLowerCase()) return raw.toUpperCase();
  return raw.charAt(0).toUpperCase() + raw.slice(1);
}

function val(v: any): string {
  if (v === null || v === undefined) return "";
  if (typeof v === "string" || typeof v === "number") return String(v);
  return Object.values(v).filter(x => x !== null && x !== undefined && x !== "").map(String).join(" · ");
}

/** Short, readable headline for one extracted fact (never JSON). */
export function factTitle(f: any): string {
  const v = f?.value && typeof f.value === "object" ? f.value : {};
  const type = String(f?.fact_type || "");
  switch (type) {
    case "medication": {
      const name = labName(v.name || f?.raw_value || "Medicine");
      const dose = v.dosage ? ` ${v.dosage}` : "";
      return `${name}${dose}`;
    }
    case "lab_result": {
      const name = labName(v.test_name || f?.field_name);
      const value = [v.value, v.unit].filter(Boolean).join(" ");
      let title = `${name}: ${value || f?.raw_value || ""}`.trim();
      const low = v.reference_range_low, high = v.reference_range_high;
      if (low && high) title += ` (normal range ${low}–${high})`;
      else if (low) title += ` (above ${low})`;
      else if (high) title += ` (below ${high})`;
      return title;
    }
    case "date":
      return `Date on document: ${prettyDate(v.date || f?.raw_value)}`;
    case "doctor":
      return `Doctor: ${v.name || f?.raw_value || "—"}`;
    case "hospital":
      return `Clinic / hospital: ${v.name || f?.raw_value || "—"}`;
    case "condition":
      return `Condition mentioned: ${pretty(v.name || v.text || f?.raw_value || "")}`;
    case "allergy":
      return `Allergy note: ${v.text || f?.raw_value || "—"}`;
    case "surgery":
      return `Surgery / procedure mentioned: ${v.text || f?.raw_value || "—"}`;
    default:
      return `${factTypeLabel(type)}: ${f?.raw_value || val(v) || "—"}`;
  }
}

/** Secondary details for a fact (frequency, route, etc.). */
export function factDetail(f: any): string {
  const v = f?.value && typeof f.value === "object" ? f.value : {};
  if (f?.fact_type === "medication") {
    return [v.frequency, v.route ? `taken by ${v.route}` : ""].filter(Boolean).join(" · ");
  }
  return "";
}

const INTEGRATION_NAMES: Record<string, string> = {
  abdm: "ABDM / ABHA — optional connector (demo only)",
  lab: "Diagnostic laboratory",
  email: "Email import",
};

export function integrationName(k: string): string {
  return INTEGRATION_NAMES[k] || pretty(k);
}

export function integrationBadge(info: any): { label: string; tone: "success" | "warn" | "info" | "default" } {
  if (info?.configured) return { label: "Connected", tone: "success" };
  if (String(info?.provider || "") === "local_import") return { label: "Local import only", tone: "info" };
  return { label: "Demo — not connected", tone: "warn" };
}
