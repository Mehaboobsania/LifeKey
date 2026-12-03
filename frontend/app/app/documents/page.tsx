"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Button, Card, Disclaimer, PageHeader, verificationTone, Spinner } from "@/components/ui";
import { api } from "@/lib/api";

export default function DocumentsPage() {
  return <RequireAuth roles={["patient", "doctor", "family_member", "caregiver"]}><AppShell><Docs /></AppShell></RequireAuth>;
}

function Docs() {
  const [docs, setDocs] = useState<any[]>([]); const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState<string | null>(null); const [facts, setFacts] = useState<any[]>([]);

  async function reload() { setLoading(true); try { setDocs(await api.documents()); } finally { setLoading(false); } }
  useEffect(() => { reload(); }, []);

  async function viewFacts(id: string) { setOpen(id); setFacts(await api.documentFacts(id)); }

  return (
    <div>
      <PageHeader title="Medical documents" subtitle="Originals preserved; extracted facts require review." action={<Link href="/app/upload" className="rounded-lg bg-lavender-500 px-4 py-2 text-sm text-white">Smart scan</Link>} />
      <Disclaimer />
      <div className="mt-5">
        {loading ? <div className="flex justify-center p-8"><Spinner /></div> : (
          <div className="space-y-3">
            {docs.map((d: any) => (
              <Card key={d.id}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-medium">{d.title || d.original_filename}</p>
                    <p className="text-xs text-slate-500">{d.doc_type} · {d.mime_type} · {(d.size_bytes / 1024).toFixed(0)} KB · {d.document_date || "no date"} · source: {d.source}</p>
                    <p className="text-xs text-slate-400">OCR: {d.ocr_engine} (conf {(d.ocr_confidence ?? 0).toFixed(2)}) · classification {(d.classification_confidence ?? 0).toFixed(2)} · extraction {(d.extraction_confidence ?? 0).toFixed(2)}</p>
                  </div>
                  <div className="flex gap-2">
                    <Badge tone={d.ocr_status === "done" ? "success" : "warn"}>{d.ocr_status}</Badge>
                    <Badge tone={verificationTone(d.verification_status)}>{d.verification_status}</Badge>
                    {d.is_duplicate && <Badge tone="danger">duplicate</Badge>}
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button variant="secondary" onClick={() => viewFacts(d.id)}>Review extracted info</Button>
                  <Button variant="secondary" onClick={() => api.verifyDocument(d.id).then(reload)}>Verify document</Button>
                  <a href={`http://localhost:8000/api/v1/documents/${d.id}/original`} className="rounded-lg border border-lavender-200 px-4 py-2 text-sm text-lavender-600" onClick={e => { e.preventDefault(); download(d.id); }}>Original file</a>
                  <Button variant="ghost" onClick={() => api.reprocessDocument(d.id).then(reload)}>Reprocess</Button>
                  <Button variant="danger" onClick={async () => { if (confirm("Delete this document and its extracted facts?")) { await api.deleteDocument(d.id); reload(); } }}>Delete</Button>
                </div>
                {open === d.id && <Facts docId={d.id} facts={facts} onChange={() => viewFacts(d.id)} />}
              </Card>
            ))}
            {!docs.length && <Card><p className="text-sm text-slate-500">No documents yet. <Link href="/app/upload" className="text-lavender-600 underline">Upload</Link>.</p></Card>}
          </div>
        )}
      </div>
    </div>
  );
}

function Facts({ docId, facts, onChange }: { docId: string; facts: any[]; onChange: () => void }) {
  return (
    <div className="mt-4 rounded-lg border border-lavender-100 bg-lavender-50 p-3">
      <p className="mb-2 text-sm font-medium">Extracted information — confirm or correct. Never auto-verified.</p>
      <ul className="space-y-2">
        {facts.map((f: any) => (
          <li key={f.id} className="rounded-lg bg-white p-2 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span><strong>{f.fact_type}</strong>{f.field_name ? ` · ${f.field_name}` : ""}: {f.raw_value || JSON.stringify(f.value)}</span>
              <Badge tone={verificationTone(f.verification_status)}>{f.verification_status} · {(f.confidence ?? 0).toFixed(2)}</Badge>
            </div>
            {f.evidence_location && <p className="text-xs text-slate-400">evidence: {f.evidence_location}{f.page ? ` p.${f.page}` : ""}</p>}
            {f.original_text && <p className="text-xs italic text-slate-500">"{f.original_text}"</p>}
            <div className="mt-1 flex gap-2">
              <Button onClick={() => api.reviewFact(docId, f.id, { verification_status: "verified" }).then(onChange)}>Confirm</Button>
              <Button variant="danger" onClick={() => api.reviewFact(docId, f.id, { verification_status: "rejected" }).then(onChange)}>Reject</Button>
            </div>
          </li>
        ))}
        {!facts.length && <li className="text-sm text-slate-500">No facts extracted. Human review may be needed.</li>}
      </ul>
    </div>
  );
}

async function download(id: string) {
  const token = localStorage.getItem("lifekey_token");
  const res = await fetch(`http://localhost:8000/api/v1/documents/${id}/original`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  const blob = await res.blob(); const url = URL.createObjectURL(blob);
  const a = document.createElement("a"); a.href = url; a.download = ""; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
}
