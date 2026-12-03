"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Disclaimer, PageHeader } from "@/components/ui";
import { api, downloadWithAuth } from "@/lib/api";

export default function BriefsPage() { return <RequireAuth roles={["patient", "doctor"]}><AppShell><Briefs /></AppShell></RequireAuth>; }

const SHARE_KEYS = ["relevant_medical_history", "documented_allergies", "current_and_recent_medications", "recent_laboratory_investigations", "relevant_consultations", "unresolved_conflicts", "missing_or_uncertain_information", "patient_questions"];

function Briefs() {
  const [briefs, setBriefs] = useState<any[]>([]); const [active, setActive] = useState<any>(null);
  async function reload() { setBriefs(await api.listBriefs().catch(() => [])); }
  useEffect(() => { reload(); }, []);

  async function create() { const b = await api.createBrief(); setActive(b); reload(); }

  return (
    <div>
      <PageHeader title="Consultation context brief" subtitle="Doctor-ready summary. Review & select what to share. Downloadable PDF." action={<Button onClick={create}>Generate brief</Button>} />
      <Disclaimer />
      {active && (
        <Card className="mt-4">
          <pre className="max-h-96 overflow-auto rounded-lg bg-slate-50 p-3 text-xs">{JSON.stringify(active.content, null, 2)}</pre>
          <div className="mt-3"><Button onClick={() => downloadWithAuth(api.briefPdfUrl(active.id), `lifekey-brief-${active.id}.pdf`)}>Download PDF</Button></div>
          <div className="mt-3"><p className="text-sm font-medium">Select what to share</p>
            <div className="mt-1 flex flex-wrap gap-2">{SHARE_KEYS.map(k => <button key={k} className="rounded-lg border border-lavender-200 px-2 py-1 text-xs text-lavender-600 hover:bg-lavender-50" onClick={async () => { const cur = active.share_selection || []; const next = cur.includes(k) ? cur.filter((x: string) => x !== k) : [...cur, k]; const r = await api.setShareSelection(active.id, next); setActive({ ...active, share_selection: r.share_selection }); }}>{k}</button>)}
            </div>
            <p className="mt-1 text-xs text-slate-500">Selected: {(active.share_selection || []).join(", ") || "none"}</p>
          </div>
        </Card>
      )}
      <Card className="mt-4"><h2 className="font-semibold">Saved briefs</h2>
        <ul className="mt-2 space-y-1 text-sm">{briefs.map((b: any) => <li key={b.id} className="flex justify-between rounded-lg border border-lavender-100 p-2"><span>{b.title} · {new Date(b.created_at).toLocaleString()}</span><Button variant="secondary" onClick={() => setActive(b)}>Open</Button></li>)}{!briefs.length && <li className="text-slate-500">None yet.</li>}</ul>
      </Card>
    </div>
  );
}
