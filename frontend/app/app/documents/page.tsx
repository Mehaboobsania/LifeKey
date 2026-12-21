"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Button, Card, Disclaimer, PageHeader, Spinner, verificationTone } from "@/components/ui";
import { api } from "@/lib/api";
import {
  docTypeLabel, factDetail, factTitle, formatBytes, ocrEngineLabel, pct, prettyDate,
  sourceLabel, statusLabel,
} from "@/lib/format";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function DocumentsPage() {
  return <RequireAuth roles={["patient", "doctor", "family_member", "caregiver"]}><AppShell><Docs /></AppShell></RequireAuth>;
}

function Docs() {
  const [docs, setDocs] = useState<any[]>([]); const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState<string | null>(null); const [facts, setFacts] = useState<any[]>([]);
  const [factsBusy, setFactsBusy] = useState(false);
  const openedFromLink = useRef(false);

  async function reload(showSpinner = true) {
    if (showSpinner) setLoading(true);
    try { setDocs((await api.documents()) || []); }
    finally { if (showSpinner) setLoading(false); }
  }
  useEffect(() => { reload(); }, []);

  async function viewFacts(id: string) {
    setOpen(id); setFactsBusy(true); setFacts([]);
    try { setFacts((await api.documentFacts(id)) || []); }
    catch { setFacts([]); }
    finally { setFactsBusy(false); }
  }

  // If we arrived from the upload page ("Review & confirm these items"), open that
  // document's extracted items straight away.
  useEffect(() => {
    if (openedFromLink.current || !docs.length || typeof window === "undefined") return;
    const wanted = new URLSearchParams(window.location.search).get("doc");
    if (wanted && docs.some((d: any) => d.id === wanted)) {
      openedFromLink.current = true;
      viewFacts(wanted);
    }
  }, [docs]);

  async function reviewFact(factId: string, status: "verified" | "rejected") {
    if (!open) return;
    await api.reviewFact(open, factId, { verification_status: status });
    await viewFacts(open);
    await reload(false);  // quietly refresh document badges
  }

  return (
    <div>
      <PageHeader title="Medical documents" subtitle="Your original files are kept safe. Anything LIFEKEY reads from them is only a suggestion until you confirm it." action={<Link href="/app/upload" className="rounded-lg bg-lavender-500 px-4 py-2 text-sm text-white">Smart scan</Link>} />
      <Disclaimer />
      <div className="mt-5">
        {loading ? <div className="flex justify-center p-8"><Spinner /></div> : (
          <div className="space-y-3">
            {docs.map((d: any) => (
              <Card key={d.id}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-medium text-slate-800">{d.title || d.original_filename}</p>
                    <p className="mt-1 text-xs text-slate-500">
                      {docTypeLabel(d.doc_type)} · {formatBytes(d.size_bytes)}
                      {d.page_count ? ` · ${d.page_count} page${d.page_count === 1 ? "" : "s"}` : ""}
                      {d.document_date ? ` · Date on document: ${prettyDate(d.document_date)}` : ""}
                      {" · "}{sourceLabel(d.source)}
                    </p>
                    <p className="mt-0.5 text-xs text-slate-400">
                      Read using {ocrEngineLabel(d.ocr_engine)} · reading confidence {pct(d.ocr_confidence)}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Badge tone={d.processing_status === "done" ? "success" : d.processing_status === "failed" ? "danger" : "warn"}>
                      {statusLabel(d.processing_status || d.ocr_status)}
                    </Badge>
                    <Badge tone={verificationTone(d.verification_status)}>{statusLabel(d.verification_status)}</Badge>
                    {d.is_duplicate && <Badge tone="danger">Possible duplicate</Badge>}
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button variant="secondary" onClick={() => (open === d.id ? setOpen(null) : viewFacts(d.id))}>
                    {open === d.id ? "Hide extracted items" : "Review extracted items"}
                  </Button>
                  <Button variant="secondary" onClick={() => api.verifyDocument(d.id).then(() => reload(false))}>Mark document as verified</Button>
                  <a href={`${API_URL}/api/v1/documents/${d.id}/original`} className="inline-flex items-center rounded-lg border border-lavender-200 px-4 py-2 text-sm text-lavender-600 hover:bg-lavender-50" onClick={e => { e.preventDefault(); download(d.id, d.original_filename || "document"); }}>Open original file</a>
                  <Button variant="ghost" onClick={() => api.reprocessDocument(d.id).then(() => window.location.reload())}>Read again</Button>
                  <Button variant="danger" onClick={async () => { if (confirm("Delete this document and everything LIFEKEY read from it?")) { await api.deleteDocument(d.id); if (open === d.id) setOpen(null); reload(false); } }}>Delete</Button>
                </div>
                {open === d.id && <Facts docId={d.id} facts={facts} busy={factsBusy} onReview={reviewFact} />}
                <details className="mt-3 text-xs text-slate-400">
                  <summary className="cursor-pointer">Technical details (for developers)</summary>
                  <pre className="mt-2 max-h-60 overflow-auto rounded-lg bg-slate-50 p-3 text-xs">{JSON.stringify(d, null, 2)}</pre>
                </details>
              </Card>
            ))}
            {!docs.length && <Card><p className="text-sm text-slate-500">No documents yet. <Link href="/app/upload" className="text-lavender-600 underline">Upload your first document</Link>.</p></Card>}
          </div>
        )}
      </div>
    </div>
  );
}

function Facts({ docId, facts, busy, onReview }: { docId: string; facts: any[]; busy: boolean; onReview: (factId: string, status: "verified" | "rejected") => void }) {
  return (
    <div className="mt-4 rounded-lg border border-lavender-100 bg-lavender-50 p-3">
      <p className="text-sm font-medium text-slate-800">What LIFEKEY found in this document</p>
      <p className="mb-2 text-xs text-slate-500">These are suggestions from reading the file. Confirm the ones that are right and reject the ones that are wrong — nothing counts as verified until you do.</p>
      {busy ? (
        <div className="flex justify-center p-4"><Spinner /></div>
      ) : (
        <ul className="space-y-2">
          {facts.map((f: any) => {
            const done = f.verification_status === "verified" || f.verification_status === "rejected";
            return (
              <li key={f.id} className="rounded-lg bg-white p-3 text-sm shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-medium text-slate-800">{factTitle(f)}</p>
                    {factDetail(f) && <p className="text-xs text-slate-500">{factDetail(f)}</p>}
                  </div>
                  <Badge tone={verificationTone(f.verification_status)}>
                    {statusLabel(f.verification_status)} · {pct(f.confidence)} confident
                  </Badge>
                </div>
                {(f.original_text || f.evidence_location) && (
                  <p className="mt-1 text-xs text-slate-500">
                    {f.original_text ? `Text in document: “${f.original_text}”` : ""}
                    {f.original_text && f.evidence_location ? " · " : ""}
                    {f.evidence_location ? `Found at ${f.evidence_location}${f.page ? `, page ${f.page}` : ""}` : ""}
                  </p>
                )}
                {!done && (
                  <div className="mt-2 flex gap-2">
                    <Button onClick={() => onReview(f.id, "verified")}>Yes, this is correct</Button>
                    <Button variant="danger" onClick={() => onReview(f.id, "rejected")}>No, remove this</Button>
                  </div>
                )}
              </li>
            );
          })}
          {!facts.length && (
            <li className="rounded-lg bg-white p-3 text-sm text-slate-500">
              No items could be read from this document automatically. The original file is stored safely; a person may need to review it manually.
            </li>
          )}
        </ul>
      )}
    </div>
  );
}

async function download(id: string, filename: string) {
  const token = localStorage.getItem("lifekey_token");
  const res = await fetch(`${API_URL}/api/v1/documents/${id}/original`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) { alert("Could not download the original file."); return; }
  const blob = await res.blob(); const url = URL.createObjectURL(blob);
  const a = document.createElement("a"); a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
}
