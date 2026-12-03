"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Card, Disclaimer, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function CompletenessPage() { return <RequireAuth roles={["patient"]}><AppShell><Completeness /></AppShell></RequireAuth>; }

function Completeness() {
  const [c, setC] = useState<any>(null);
  useEffect(() => { api.completeness().then(setC).catch(() => {}); }, []);
  if (!c) return <Card>Loading…</Card>;
  return (
    <div>
      <PageHeader title="Medical Memory Completeness" subtitle="Documentation coverage — NOT a clinical health score." />
      <Disclaimer />
      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card><p className="text-sm text-slate-500">Completeness index</p><p className="mt-1 text-3xl font-semibold">{c.completeness_index}%</p><p className="text-xs text-slate-400">documentation coverage</p></Card>
        <Card><p className="text-sm text-slate-500">Unresolved conflicts</p><p className="mt-1 text-3xl font-semibold">{c.unresolved_conflicts}</p></Card>
        <Card><p className="text-sm text-slate-500">Unverified information</p><p className="mt-1 text-3xl font-semibold">{c.unverified_information}</p></Card>
        <Card><p className="text-sm text-slate-500">Events without dates</p><p className="mt-1 text-3xl font-semibold">{c.date_coverage?.events_without_dates ?? 0}</p></Card>
      </div>

      <Card className="mt-4"><h2 className="mb-2 font-semibold">Available records</h2><pre className="text-sm">{JSON.stringify(c.available_records, null, 2)}</pre></Card>

      <Card className="mt-4"><h2 className="mb-2 font-semibold">Category coverage</h2>
        <ul className="space-y-1 text-sm">{Object.entries(c.category_coverage || {}).map(([k, v]: any) => <li key={k} className="flex justify-between"><span>{k}</span><Badge tone={v ? "success" : "warn"}>{v ? "documented" : "missing"}</Badge></li>)}</ul>
      </Card>

      <Card className="mt-4"><h2 className="mb-2 font-semibold">Missing categories</h2><p className="text-sm">{c.missing_categories?.join(", ") || "None"}</p></Card>

      <Card className="mt-4"><h2 className="mb-2 font-semibold">Timeline gaps</h2>
        <ul className="space-y-1 text-sm">{(c.timeline_gaps || []).map((g: any, i: number) => <li key={i}>{g.from} → {g.to} ({g.days} days)</li>)}{!c.timeline_gaps?.length && <li className="text-slate-500">No large gaps detected.</li>}</ul>
      </Card>

      <Card className="mt-4"><h2 className="mb-2 font-semibold">Source coverage</h2><pre className="text-sm">{JSON.stringify(c.source_coverage, null, 2)}</pre></Card>
      <Card className="mt-4"><h2 className="mb-2 font-semibold">Date coverage</h2><pre className="text-sm">{JSON.stringify(c.date_coverage, null, 2)}</pre></Card>
      <Card className="mt-4"><h2 className="mb-2 font-semibold">Historical comparisons</h2><p className="text-sm text-slate-500">See documented lab series with units, dates & source links via the timeline / AI assistant. No unsupported predictions.</p></Card>
    </div>
  );
}
