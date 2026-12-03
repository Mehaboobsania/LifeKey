"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Button, Card, Disclaimer, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function ConflictsPage() { return <RequireAuth roles={["patient", "doctor"]}><AppShell><Conflicts /></AppShell></RequireAuth>; }

function Conflicts() {
  const [conflicts, setConflicts] = useState<any[]>([]); const [status, setStatus] = useState("open"); const [sources, setSources] = useState<any>(null);

  async function reload() { setConflicts(await api.conflicts(status === "all" ? undefined : status)); }
  useEffect(() => { reload(); }, [status]);

  return (
    <div>
      <PageHeader title="Conflict resolution queue" subtitle="Medical Memory Integrity Engine. Nothing is silently overwritten; originals preserved." />
      <Disclaimer />
      <div className="mt-4 flex gap-2"><select className="rounded-lg border border-slate-300 px-3 py-2 text-sm" value={status} onChange={e => setStatus(e.target.value)}><option value="open">open</option><option value="resolved">resolved</option><option value="dismissed">dismissed</option><option value="all">all</option></select></div>
      <div className="mt-4 space-y-3">
        {conflicts.map((c: any) => (
          <Card key={c.id}>
            <div className="flex flex-wrap items-center justify-between gap-2"><p className="font-medium">{c.description}</p><Badge tone={c.severity === "high" ? "danger" : c.severity === "medium" ? "warn" : "default"}>{c.conflict_type} · {c.severity}</Badge></div>
            <div className="mt-2 grid gap-2 text-xs sm:grid-cols-2">
              <div className="rounded-lg bg-slate-50 p-2"><strong>Source A</strong><pre className="mt-1 overflow-auto">{JSON.stringify(c.source_a_snapshot, null, 1)}</pre><p className="text-slate-400">doc {c.source_a_document_id || "n/a"} · {c.source_a_date || "n/a"} · conf {c.source_a_confidence ?? "n/a"}</p></div>
              <div className="rounded-lg bg-slate-50 p-2"><strong>Source B</strong><pre className="mt-1 overflow-auto">{JSON.stringify(c.source_b_snapshot, null, 1)}</pre><p className="text-slate-400">doc {c.source_b_document_id || "n/a"} · {c.source_b_date || "n/a"} · conf {c.source_b_confidence ?? "n/a"}</p></div>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button variant="secondary" onClick={async () => setSources(await api.conflictSources(c.id))}>Show both sources</Button>
              <Button onClick={async () => { await api.resolveConflict(c.id, { resolution_type: "confirm_a", resolution_note: "Confirmed source A" }); reload(); }}>Confirm A</Button>
              <Button onClick={async () => { await api.resolveConflict(c.id, { resolution_type: "confirm_b", resolution_note: "Confirmed source B" }); reload(); }}>Confirm B</Button>
              <Button variant="secondary" onClick={async () => { await api.resolveConflict(c.id, { resolution_type: "corrected", resolution_note: "Corrected value; original preserved" }); reload(); }}>Correct</Button>
              <Button variant="ghost" onClick={async () => { await api.resolveConflict(c.id, { resolution_type: "dismissed", resolution_note: "Not a conflict" }); reload(); }}>Dismiss</Button>
            </div>
            {sources && <pre className="mt-2 max-h-60 overflow-auto rounded-lg bg-slate-50 p-2 text-xs">{JSON.stringify(sources, null, 2)}</pre>}
          </Card>
        ))}
        {!conflicts.length && <Card><p className="text-sm text-slate-500">No conflicts in this view.</p></Card>}
      </div>
    </div>
  );
}
