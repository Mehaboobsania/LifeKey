"use client";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Disclaimer, PageHeader } from "@/components/ui";
import { api, downloadWithAuth } from "@/lib/api";

export default function ExportPage() { return <RequireAuth roles={["patient"]}><AppShell><Export /></AppShell></RequireAuth>; }

function Export() {
  return (
    <div>
      <PageHeader title="Export your medical information" subtitle="Your data, portable. Persistent after restart." />
      <Disclaimer />
      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        <Card><h3 className="font-medium">JSON</h3><p className="text-sm text-slate-500">Complete structured export.</p><div className="mt-2"><Button onClick={async () => downloadJson(await api.exportJson(), "lifekey-export.json")}>Download JSON</Button></div></Card>
        <Card><h3 className="font-medium">CSV</h3><p className="text-sm text-slate-500">Timeline events.</p><div className="mt-2"><Button onClick={() => downloadWithAuth(api.exportCsvUrl(), "lifekey-timeline.csv")}>Download CSV</Button></div></Card>
        <Card><h3 className="font-medium">FHIR bundle</h3><p className="text-sm text-slate-500">FHIR-compatible interoperability. Not certified.</p><div className="mt-2"><Button onClick={async () => downloadJson(await api.exportFhir(), "lifekey-fhir.json")}>Download FHIR</Button></div></Card>
        <Card><h3 className="font-medium">PDF summary</h3><p className="text-sm text-slate-500">Human-readable medical summary.</p><div className="mt-2"><Button onClick={() => downloadWithAuth(api.exportPdfUrl(), "lifekey-summary.pdf")}>Download PDF</Button></div></Card>
      </div>
      <Card className="mt-4"><h3 className="font-medium">Data retention & deletion</h3><p className="text-sm text-slate-500">You can delete individual records in Documents/Timeline. Request full deletion review.</p><div className="mt-2"><Button variant="danger" onClick={async () => { if (confirm("Request deletion review of your data?")) { const r = await api.requestDeletion(); alert(r.note); } }}>Request deletion</Button></div></Card>
    </div>
  );
}

function downloadJson(obj: any, name: string) { const b = new Blob([JSON.stringify(obj, null, 2)], { type: "application/json" }); const u = URL.createObjectURL(b); const a = document.createElement("a"); a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(u); }
