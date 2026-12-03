"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Button, Card, Disclaimer, Field, PageHeader, inputClass, verificationTone, Spinner } from "@/components/ui";
import { api } from "@/lib/api";

const TYPES = ["consultation", "symptom", "medication", "prescription", "diagnosis", "surgery", "hospitalization", "lab_test", "diagnostic_test", "allergy", "immunization", "procedure", "follow_up", "appointment", "patient_reported", "other"];

export default function TimelinePage() {
  return <RequireAuth roles={["patient", "doctor", "family_member", "caregiver"]}><AppShell><Timeline /></AppShell></RequireAuth>;
}

function Timeline() {
  const [events, setEvents] = useState<any[]>([]); const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ event_type: "patient_reported", title: "", description: "", event_date: "", provider: "", hospital: "" });

  async function reload() { setLoading(true); try { setEvents(await api.timeline()); } finally { setLoading(false); } }
  useEffect(() => { reload(); }, []);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    await api.createEvent({ ...form, event_date: form.event_date || null, source_type: "patient_reported" });
    setForm({ event_type: "patient_reported", title: "", description: "", event_date: "", provider: "", hospital: "" });
    reload();
  }

  return (
    <div>
      <PageHeader title="Medical timeline" subtitle="Lifelong chronological memory with provenance." />
      <Disclaimer />
      <Card className="my-5">
        <h2 className="mb-3 font-semibold">Add a patient-reported event</h2>
        <form onSubmit={add} className="grid gap-3 sm:grid-cols-2">
          <Field label="Type"><select className={inputClass} value={form.event_type} onChange={e => setForm(f => ({ ...f, event_type: e.target.value }))}>{TYPES.map(t => <option key={t}>{t}</option>)}</select></Field>
          <Field label="Date"><input className={inputClass} type="date" value={form.event_date} onChange={e => setForm(f => ({ ...f, event_date: e.target.value }))} /></Field>
          <Field label="Title"><input className={inputClass} value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))} required /></Field>
          <Field label="Provider"><input className={inputClass} value={form.provider} onChange={e => setForm(f => ({ ...f, provider: e.target.value }))} /></Field>
          <Field label="Hospital"><input className={inputClass} value={form.hospital} onChange={e => setForm(f => ({ ...f, hospital: e.target.value }))} /></Field>
          <div className="sm:col-span-2"><Field label="Description"><textarea className={inputClass} value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))} /></Field></div>
          <div className="sm:col-span-2"><Button type="submit">Add event (patient-reported)</Button></div>
        </form>
      </Card>

      {loading ? <div className="flex justify-center p-8"><Spinner /></div> : (
        <ol className="relative space-y-4 border-l border-lavender-200 pl-5">
          {events.map((e: any) => (
            <li key={e.id} className="relative">
              <span className="absolute -left-[1.4rem] mt-1 h-3 w-3 rounded-full bg-lavender-400" aria-hidden />
              <Card>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div><p className="text-xs text-slate-500">{e.event_date || "no date"} · {e.event_type}</p><p className="font-medium">{e.title}</p></div>
                  <Badge tone={verificationTone(e.verification_status)}>{e.verification_status}</Badge>
                </div>
                {e.description && <p className="mt-1 text-sm text-slate-600">{e.description}</p>}
                <p className="mt-1 text-xs text-slate-400">source: {e.source_type}{e.provider ? ` · ${e.provider}` : ""}{e.hospital ? ` · ${e.hospital}` : ""}</p>
                <div className="mt-2"><Button variant="danger" onClick={async () => { if (confirm("Delete this event?")) { await api.deleteEvent(e.id); reload(); } }}>Delete</Button></div>
              </Card>
            </li>
          ))}
          {!events.length && <li className="text-sm text-slate-500">No events yet.</li>}
        </ol>
      )}
    </div>
  );
}
