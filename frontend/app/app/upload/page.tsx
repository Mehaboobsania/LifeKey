"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Button, Card, Disclaimer, Field, PageHeader, inputClass, Spinner, verificationTone } from "@/components/ui";
import { api } from "@/lib/api";
import {
  docTypeLabel, factDetail, factTitle, formatBytes, integrationBadge, integrationName,
  ocrEngineLabel, pct, sourceLabel, statusLabel,
} from "@/lib/format";

const SOURCES = [
  ["uploaded", "Smart scan / upload (file on my phone or computer)"],
  ["email", "Email attachment I saved"],
  ["hospital_portal", "File downloaded from a hospital portal"],
  ["lab", "Lab report"],
  ["patient", "I typed / scanned this myself"],
  ["abdm", "ABDM / ABHA demo connector (optional — not required)"],
];

export default function UploadPage() {
  return <RequireAuth roles={["patient"]}><AppShell><Upload /></AppShell></RequireAuth>;
}

type Result = { doc: any; facts: any[]; note?: string; raw: any };

function Upload() {
  const [file, setFile] = useState<File | null>(null);
  const [source, setSource] = useState("uploaded");
  const [title, setTitle] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [fileKey, setFileKey] = useState(0);
  const [integrations, setIntegrations] = useState<Record<string, any> | null>(null);

  useEffect(() => { api.integrationStatus().then(setIntegrations).catch(() => {}); }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setResult(null);
    if (!file) { setErr("Choose a PDF, JPG, JPEG or PNG file first."); return; }
    if (file.size > 25 * 1024 * 1024) { setErr("That file is too large. The maximum size is 25 MB."); return; }
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("source", source);
      form.append("title", title);
      let res: any;
      if (source === "email") res = await api.importEmail(form);
      else if (source === "hospital_portal") res = await api.importHospitalPortal(form);
      else res = await api.uploadDocument(form);

      // The upload endpoints return slightly different shapes; normalise them so
      // the patient always sees the same readable result.
      const docId: string | undefined = res?.id || res?.document_id;
      let doc: any = res?.id ? res : null;
      if (docId && !doc) {
        try {
          const list = await api.documents();
          doc = (list || []).find((d: any) => d.id === docId) || { id: docId };
        } catch { doc = { id: docId }; }
      }
      let facts: any[] = [];
      if (docId) {
        try { facts = (await api.documentFacts(docId)) || []; } catch { facts = []; }
      }
      setResult({ doc: doc || {}, facts, note: res?.note, raw: res });
      setFile(null); setTitle(""); setFileKey(k => k + 1);
      if (source === "email" || source === "hospital_portal") setSource("uploaded");
    } catch (ex: any) { setErr(ex.message || "Upload failed. Please try again."); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <PageHeader title="Smart scan & upload" subtitle="Add a PDF or photo of a medical document. LIFEKEY reads it and shows you what it found — nothing is marked as verified until you confirm it." />
      <Disclaimer />

      <Card className="mt-5 max-w-2xl">
        <form onSubmit={submit} className="space-y-4">
          <Field label="Where is this document from?" hint="Choose the closest match. Email and hospital-portal options treat the file as an attachment you downloaded.">
            <select className={inputClass} value={source} onChange={e => setSource(e.target.value)}>
              {SOURCES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
          <Field label="Title (optional)" hint="For example: “Blood test – December”. If left blank we use the file name.">
            <input className={inputClass} value={title} onChange={e => setTitle(e.target.value)} placeholder="e.g. Blood test – December" />
          </Field>
          <Field label="File (PDF, JPG, JPEG, PNG — max 25 MB)" hint="On a phone you can take a photo of a paper document; your browser may offer the camera.">
            <input key={fileKey} className={inputClass} type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" capture="environment"
              onChange={e => setFile(e.target.files?.[0] || null)} />
          </Field>
          {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
          <Button type="submit" disabled={busy}>{busy ? "Reading your document…" : "Upload & process"}</Button>
          {busy && (
            <p className="flex items-center gap-2 text-xs text-slate-500">
              <Spinner /> Typed PDFs take a few seconds. Photos and scanned pages can take longer while text recognition runs. Please keep this page open.
            </p>
          )}
        </form>
      </Card>

      {result && <UploadResult result={result} onReset={() => setResult(null)} />}

      <Card className="mt-5 max-w-2xl">
        <h2 className="font-semibold">Optional connectors — not required for LIFEKEY</h2>
        <p className="mt-1 text-sm text-slate-500">
          LIFEKEY is a personal medical memory, not an ABDM/ABHA portal. It works from your own uploads without ABHA, a hospital login or ABDM. These connectors are optional: LIFEKEY is not yet connected to real hospitals, laboratories, ABDM/ABHA or your email inbox, and anything coming through them is clearly labelled demo data.
        </p>
        {!integrations ? (
          <div className="mt-4 flex justify-center p-4"><Spinner /></div>
        ) : (
          <ul className="mt-3 space-y-2">
            {Object.entries(integrations).map(([key, info]: [string, any]) => {
              const badge = integrationBadge(info);
              const hiTypes: string[] = Array.isArray(info?.supported_hi_types) ? info.supported_hi_types : [];
              return (
                <li key={key} className="rounded-lg border border-lavender-100 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-medium text-slate-800">{integrationName(key)}</span>
                    <Badge tone={badge.tone}>{badge.label}</Badge>
                  </div>
                  {info?.note && <p className="mt-1 text-xs text-slate-500">{info.note}</p>}
                  {hiTypes.length > 0 && (
                    <p className="mt-1 text-xs text-slate-400">Demo record types: {hiTypes.join(", ")}</p>
                  )}
                </li>
              );
            })}
          </ul>
        )}
        {integrations && (
          <details className="mt-3 text-xs text-slate-500">
            <summary className="cursor-pointer">Technical details (for developers)</summary>
            <pre className="mt-2 max-h-60 overflow-auto rounded-lg bg-slate-50 p-3">{JSON.stringify(integrations, null, 2)}</pre>
          </details>
        )}
      </Card>
    </div>
  );
}

function UploadResult({ result, onReset }: { result: Result; onReset: () => void }) {
  const { doc, facts } = result;
  const dup = !!doc.is_duplicate;
  const verification = doc.verification_status || "requires_review";
  const reviewUrl = doc.id ? `/app/documents?doc=${doc.id}` : "/app/documents";
  const preview = facts.slice(0, 6);

  return (
    <Card className="mt-4 max-w-2xl">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-slate-800">
            {dup ? "This file looks like one you already uploaded" : "Document uploaded and read"}
          </h2>
          <p className="mt-0.5 break-all text-sm text-slate-500">{doc.title || doc.original_filename || "Your document"}</p>
        </div>
        <Badge tone={verificationTone(verification)}>{statusLabel(verification)}</Badge>
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-3">
        <Info label="Type" value={docTypeLabel(doc.doc_type)} />
        <Info label="Pages" value={doc.page_count ? String(doc.page_count) : "1"} />
        <Info label="Size" value={formatBytes(doc.size_bytes)} />
        <Info label="Source" value={sourceLabel(doc.source || "uploaded")} />
        <Info label="How it was read" value={ocrEngineLabel(doc.ocr_engine)} />
        <Info label="Reading confidence" value={pct(doc.ocr_confidence)} />
      </dl>

      {dup && (
        <p className="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
          The same file was uploaded before. A copy has been saved, but please compare it with your existing document before confirming anything.
        </p>
      )}

      {result.note && !dup && (
        <p className="mt-3 rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-800">{result.note}</p>
      )}

      {facts.length > 0 ? (
        <div className="mt-4">
          <p className="text-sm font-medium text-slate-800">
            LIFEKEY found {facts.length} item{facts.length === 1 ? "" : "s"} that may be in this document
          </p>
          <p className="text-xs text-slate-500">These are suggestions from reading the file. Please check each one — nothing is verified yet.</p>
          <ul className="mt-2 space-y-1 rounded-lg border border-lavender-100 bg-lavender-50/50 p-3 text-sm text-slate-700">
            {preview.map((f: any) => (
              <li key={f.id}>
                <span className="mr-1 text-lavender-500">•</span>
                {factTitle(f)}
                {factDetail(f) ? <span className="text-slate-500"> · {factDetail(f)}</span> : null}
              </li>
            ))}
            {facts.length > preview.length && (
              <li className="text-xs text-slate-500">…and {facts.length - preview.length} more</li>
            )}
          </ul>
        </div>
      ) : (
        <p className="mt-4 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-600">
          No structured items (medicines, lab values or dates) could be pulled out of this document. The original file is saved safely — you can open it any time from Medical documents.
        </p>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        <Link href={reviewUrl} className="inline-flex items-center justify-center rounded-lg bg-lavender-500 px-4 py-2 text-sm font-medium text-white hover:bg-lavender-600">
          {facts.length > 0 ? "Review & confirm these items" : "Open in Medical documents"}
        </Link>
        <Link href="/app/timeline" className="inline-flex items-center justify-center rounded-lg border border-lavender-200 bg-white px-4 py-2 text-sm font-medium text-lavender-600 hover:bg-lavender-50">
          Go to timeline
        </Link>
        <Button variant="ghost" onClick={onReset}>Upload another document</Button>
      </div>

      <details className="mt-4 text-xs text-slate-500">
        <summary className="cursor-pointer">Technical details (for developers)</summary>
        <pre className="mt-2 max-h-60 overflow-auto rounded-lg bg-slate-50 p-3">{JSON.stringify(result.raw, null, 2)}</pre>
      </details>
    </Card>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-slate-400">{label}</dt>
      <dd className="font-medium text-slate-700">{value || "—"}</dd>
    </div>
  );
}
