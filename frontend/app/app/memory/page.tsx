"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Disclaimer, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

const B = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function MemoryInsights() { return <RequireAuth roles={["patient"]}><AppShell><Inner /></AppShell></RequireAuth>; }

async function get(path: string) { const t = localStorage.getItem("lifekey_token"); const r = await fetch(B + "/api/v1" + path, { headers: t ? { Authorization: `Bearer ${t}` } : {} }); return r.json(); }

function Inner() {
  const [deltas, setDeltas] = useState<any>(null);
  const [steward, setSteward] = useState<any>(null);
  const [safety, setSafety] = useState<any>(null);
  const [reminders, setReminders] = useState<any>(null);
  const [lifemap, setLifemap] = useState<any>(null);
  const [locations, setLocations] = useState<any[]>([]);

  useEffect(() => {
    get("/memory/deltas").then(setDeltas).catch(() => {});
    get("/memory/steward").then(setSteward).catch(() => {});
    get("/memory/safety-summary").then(setSafety).catch(() => {});
    get("/memory/reminders").then(setReminders).catch(() => {});
    get("/memory/life-map").then(setLifemap).catch(() => {});
    get("/locations").then(setLocations).catch(() => {});
  }, []);

  return <div>
    <PageHeader title="Memory insights" subtitle="What changed, hygiene, documented flags, reminders. NOT clinical assessment." />
    <Disclaimer />
    <div className="mt-5 grid gap-4 lg:grid-cols-2">
      <Card><h2 className="font-semibold">What changed (documented)</h2><pre className="mt-2 max-h-60 overflow-auto text-xs">{JSON.stringify(deltas, null, 1)}</pre></Card>
      <Card><h2 className="font-semibold">Memory hygiene</h2><ul className="mt-2 list-disc pl-5 text-sm">{(steward?.memory_hygiene_nudges || []).map((n: string, i: number) => <li key={i}>{n}</li>)}</ul>{!steward?.memory_hygiene_nudges?.length && <p className="text-sm text-slate-500">No nudges.</p>}<p className="mt-1 text-xs text-slate-400">{steward?.note}</p></Card>
      <Card><h2 className="font-semibold">Documented safety summary</h2><p className="text-xs text-amber-700">{safety?.note}</p><ul className="mt-2 list-disc pl-5 text-sm">{(safety?.documented_flags || []).map((f: any, i: number) => <li key={i}>{f.type}: {f.medication} - {f.note}</li>)}</ul>{!safety?.documented_flags?.length && <p className="text-sm text-slate-500">No documented flags.</p>}</Card>
      <Card><h2 className="font-semibold">Reminders</h2><p className="text-xs text-slate-400">{reminders?.note}</p><ul className="mt-2 list-disc pl-5 text-sm">{(reminders?.appointment_reminders || []).map((a: any, i: number) => <li key={i}>{a.title} {a.date}</li>)}{(reminders?.open_care_tasks || []).map((t: any) => <li key={t.id}>Task: {t.title}</li>)}</ul></Card>
      <Card className="lg:col-span-2"><h2 className="font-semibold">Locations (which hospital / clinic / lab)</h2><ul className="mt-2 list-disc pl-5 text-sm">{locations.map((l: any) => <li key={l.id}>{l.name} ({l.type}){l.city ? `, ${l.city}` : ""}{l.address ? ` - ${l.address}` : ""}</li>)}</ul>{!locations.length && <p className="text-sm text-slate-500">No locations.</p>}</Card>
      <Card className="lg:col-span-2"><h2 className="font-semibold">Life map</h2><pre className="mt-2 max-h-72 overflow-auto text-xs">{JSON.stringify(lifemap?.life_map, null, 1)}</pre></Card>
    </div>
    <Card className="mt-4"><h2 className="font-semibold">Appointment prep</h2><p className="text-sm text-slate-500">Generate a doctor-ready packet + suggested questions.</p><div className="mt-2"><Button onClick={async () => { const p = await api.createBrief(); alert('Brief created in Briefs. Suggested questions + prep available via API /briefs/prep.'); }}>Prepare for appointment</Button></div></Card>
  </div>;
}
