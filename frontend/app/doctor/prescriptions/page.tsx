"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

export default function PrescriptionsPage() { return <RequireAuth roles={["doctor"]}><AppShell><Rx /></AppShell></RequireAuth>; }

function Rx() {
  const [patients, setPatients] = useState<any[]>([]); const [pid, setPid] = useState("");
  const [form, setForm] = useState({ medication_name: "", dosage: "", frequency: "", duration: "", instructions: "", prescribed_date: "" }); const [msg, setMsg] = useState("");
  useEffect(() => { api.authorisedPatients().then(setPatients); }, []);

  async function add(e: React.FormEvent) { e.preventDefault(); if (!pid) return; await api.addPrescription({ ...form, prescribed_date: form.prescribed_date || null }, pid); setMsg("Prescription added."); setForm({ medication_name: "", dosage: "", frequency: "", duration: "", instructions: "", prescribed_date: "" }); }

  return <div><PageHeader title="Add prescription" subtitle="Never invent medication names/dosage; verify." />
    <Card className="max-w-2xl"><form onSubmit={add} className="space-y-3">
      <Field label="Patient"><select className={inputClass} value={pid} onChange={e => setPid(e.target.value)} required><option value="">Select…</option>{patients.map(p => <option key={p.patient_id} value={p.patient_id}>{p.name || p.patient_code}</option>)}</select></Field>
      <Field label="Medication"><input className={inputClass} value={form.medication_name} onChange={e => setForm(f => ({ ...f, medication_name: e.target.value }))} required /></Field>
      <div className="grid grid-cols-2 gap-3"><Field label="Dosage"><input className={inputClass} value={form.dosage} onChange={e => setForm(f => ({ ...f, dosage: e.target.value }))} /></Field><Field label="Frequency"><input className={inputClass} value={form.frequency} onChange={e => setForm(f => ({ ...f, frequency: e.target.value }))} /></Field></div>
      <Field label="Duration"><input className={inputClass} value={form.duration} onChange={e => setForm(f => ({ ...f, duration: e.target.value }))} /></Field>
      <Field label="Instructions"><textarea className={inputClass} value={form.instructions} onChange={e => setForm(f => ({ ...f, instructions: e.target.value }))} /></Field>
      <Field label="Date"><input className={inputClass} type="date" value={form.prescribed_date} onChange={e => setForm(f => ({ ...f, prescribed_date: e.target.value }))} /></Field>
      <Button type="submit">Add prescription</Button>
    </form>{msg && <p className="mt-3 text-sm text-teal-600">{msg}</p>}</Card></div>;
}
