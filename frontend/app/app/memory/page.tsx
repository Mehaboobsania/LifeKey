"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Disclaimer, Field, PageHeader, Spinner, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

// Same-origin /api/v1 is proxied server-side by Next.js (works on laptop, LAN and tunnel).
// Only use an explicit NEXT_PUBLIC_API_URL if one was configured.
const B = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

export default function MemoryInsights() { return <RequireAuth roles={["patient"]}><AppShell><Inner /></AppShell></RequireAuth>; }

async function get(path: string) {
  const t = localStorage.getItem("lifekey_token");
  const r = await fetch(B + "/api/v1" + path, { headers: t ? { Authorization: `Bearer ${t}` } : {} });
  if (!r.ok) throw new Error(`Request failed (${r.status})`);
  return r.json();
}

function Inner() {
  const [deltas, setDeltas] = useState<any>(null);
  const [steward, setSteward] = useState<any>(null);
  const [safety, setSafety] = useState<any>(null);
  const [reminders, setReminders] = useState<any>(null);
  const [lifemap, setLifemap] = useState<any>(null);
  const [locations, setLocations] = useState<any[]>([]);

  // Appointment prep
  const [apptTitle, setApptTitle] = useState("");
  const [prepQuestion, setPrepQuestion] = useState("");
  const [prep, setPrep] = useState<any>(null);
  const [prepBusy, setPrepBusy] = useState(false);
  const [prepErr, setPrepErr] = useState("");

  useEffect(() => {
    get("/memory/deltas").then(setDeltas).catch(() => {});
    get("/memory/steward").then(setSteward).catch(() => {});
    get("/memory/safety-summary").then(setSafety).catch(() => {});
    get("/memory/reminders").then(setReminders).catch(() => {});
    get("/memory/life-map").then(setLifemap).catch(() => {});
    get("/locations").then(setLocations).catch(() => {});
  }, []);

  async function prepareAppointment(e: React.FormEvent) {
    e.preventDefault();
    setPrepErr(""); setPrepBusy(true);
    try {
      const questions = prepQuestion.trim() ? [prepQuestion.trim()] : [];
      const r = await api.briefPrep({ appointment_title: apptTitle.trim() || "Appointment", questions });
      setPrep(r);
      setPrepQuestion("");
    } catch (ex: any) {
      setPrepErr(ex.message || "Could not prepare the appointment summary.");
    } finally {
      setPrepBusy(false);
    }
  }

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

    <Card className="mt-4">
      <h2 className="font-semibold">Appointment prep</h2>
      <p className="text-sm text-slate-500">
        Builds a doctor-ready summary from your <strong>documented records only</strong> — allergies, medicines, conditions,
        recent labs, unresolved conflicts, missing information and questions to ask. It is saved in <strong>Briefs</strong>,
        where you can review it, choose what to share and download a PDF. It is not a diagnosis.
      </p>
      <form onSubmit={prepareAppointment} className="mt-3 grid gap-3 sm:grid-cols-2">
        <Field label="Appointment / doctor (optional)" hint="e.g. Annual check with Dr. Rao">
          <input className={inputClass} value={apptTitle} onChange={e => setApptTitle(e.target.value)}
            placeholder="Appointment" maxLength={180} />
        </Field>
        <Field label="One question you want to ask (optional)">
          <input className={inputClass} value={prepQuestion} onChange={e => setPrepQuestion(e.target.value)}
            placeholder="e.g. Are my current medicines still appropriate?" maxLength={300} />
        </Field>
        <div className="sm:col-span-2">
          <Button type="submit" disabled={prepBusy}>{prepBusy ? "Preparing…" : "Prepare for appointment"}</Button>
        </div>
      </form>
      {prepErr && <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{prepErr}</p>}

      {prepBusy && <div className="mt-4 flex items-center gap-2 text-sm text-slate-500"><Spinner /> Preparing summary from documented records…</div>}

      {prep && <PrepResult prep={prep} />}
    </Card>
  </div>;
}

function PrepResult({ prep }: { prep: any }) {
  const p = prep.prep_packet || {};
  const list = (items: any[] | undefined, fmt: (x: any) => string, fallback = "Not documented") =>
    items?.length ? <ul className="list-disc pl-5">{items.map((x, i) => <li key={i}>{fmt(x)}</li>)}</ul> : <p className="text-slate-500">{fallback}</p>;
  return (
    <div className="mt-4 rounded-xl border border-lavender-100 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold">Appointment prep ready — {prep.appointment_title}</h3>
          <p className="text-xs text-slate-500">{prep.brief_title} · saved to Briefs · {prep.saved ? "draft" : "not saved"}</p>
        </div>
        <Link href="/app/briefs" className="rounded-lg border border-lavender-200 px-3 py-1.5 text-sm text-lavender-600 hover:bg-lavender-50">
          Open Briefs / download PDF
        </Link>
      </div>
      <p className="mt-2 text-xs text-slate-500">{prep.note}</p>

      <div className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Allergies</h4>
          {list(p.documented_allergies, (a: any) => [a.allergen, a.reaction, a.severity].filter(Boolean).join(" · "))}
        </div>
        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Conditions</h4>
          {list(p.relevant_medical_history, (c: any) => [c.name, c.status ? `(${c.status})` : ""].filter(Boolean).join(" "))}
        </div>
        <div className="sm:col-span-2">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Current &amp; recent medicines</h4>
          {list(p.current_and_recent_medications, (m: any) => [m.name, m.dosage, m.frequency, m.status ? `[${m.status}]` : ""].filter(Boolean).join(" "))}
        </div>
        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Recent lab results</h4>
          {list(p.recent_laboratory_investigations, (r: any) => [r.test, r.value, r.unit, r.date ? `(${r.date})` : ""].filter(Boolean).join(" "))}
        </div>
        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Unresolved / missing information</h4>
          {list([...(p.unresolved_conflicts || []), ...(p.missing_or_uncertain_information || [])],
            (x: any) => typeof x === "string" ? x : [x.type, x.description].filter(Boolean).join(": "),
            "None documented")}
        </div>
        <div className="sm:col-span-2">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Questions to ask / confirm</h4>
          {list(prep.suggested_questions, (q: any) => String(q), "No questions suggested")}
        </div>
      </div>

      <details className="mt-4 text-xs text-slate-500">
        <summary className="cursor-pointer text-lavender-600 underline">Technical details (raw packet)</summary>
        <pre className="mt-2 max-h-80 overflow-auto rounded-lg bg-slate-50 p-3">{JSON.stringify(p, null, 2)}</pre>
      </details>
    </div>
  );
}
