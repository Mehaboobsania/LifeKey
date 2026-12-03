"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

export default function SharePage() { return <RequireAuth roles={["doctor"]}><AppShell><Share /></AppShell></RequireAuth>; }

function Share() {
  const [patients, setPatients] = useState<any[]>([]); const [pid, setPid] = useState(""); const [title, setTitle] = useState(""); const [notes, setNotes] = useState(""); const [msg, setMsg] = useState("");
  useEffect(() => { api.authorisedPatients().then(setPatients); }, []);
  async function share(e: React.FormEvent) { e.preventDefault(); if (!pid) return; await api.doctorShareSummary(pid, { title, notes, structured: { notes } }); setMsg("Shared to patient memory (doctor-added, provider-verified)."); setTitle(""); setNotes(""); }
  return <div><PageHeader title="Doctor Quick Share" subtitle="Add consultation summary / prescription to patient memory." />
    <Card className="max-w-2xl"><form onSubmit={share} className="space-y-3">
      <Field label="Patient"><select className={inputClass} value={pid} onChange={e => setPid(e.target.value)} required><option value="">Select…</option>{patients.map(p => <option key={p.patient_id} value={p.patient_id}>{p.name || p.patient_code}</option>)}</select></Field>
      <Field label="Title"><input className={inputClass} value={title} onChange={e => setTitle(e.target.value)} required /></Field>
      <Field label="Summary"><textarea className={inputClass} value={notes} onChange={e => setNotes(e.target.value)} /></Field>
      <Button type="submit">Share</Button>
    </form>{msg && <p className="mt-3 text-sm text-teal-600">{msg}</p>}</Card></div>;
}
