"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

export default function NotesPage() { return <RequireAuth roles={["doctor"]}><AppShell><Notes /></AppShell></RequireAuth>; }

function Notes() {
  const [patients, setPatients] = useState<any[]>([]); const [pid, setPid] = useState(""); const [form, setForm] = useState({ title: "", notes: "", consultation_date: "" }); const [msg, setMsg] = useState("");
  const [profile, setProfile] = useState<any>(null);
  useEffect(() => { api.authorisedPatients().then(setPatients); api.doctorMe().then(setProfile); }, []);

  async function saveProfile() { await api.updateDoctorMe(profile?.profile || {}); setMsg("Profile saved."); }

  async function addNote(e: React.FormEvent) { e.preventDefault(); if (!pid) return; await api.addNote(pid, form); setMsg("Note added (provider-verified)."); setForm({ title: "", notes: "", consultation_date: "" }); }

  return (
    <div>
      <PageHeader title="Consultation notes" subtitle="Add clinical notes to an authorised patient." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-3"><h2 className="font-semibold">Your profile</h2>
          <Field label="License"><input className={inputClass} value={profile?.profile?.license_number || ""} onChange={e => setProfile({ ...profile, profile: { ...profile.profile, license_number: e.target.value } })} /></Field>
          <Field label="Specialization"><input className={inputClass} value={profile?.profile?.specialization || ""} onChange={e => setProfile({ ...profile, profile: { ...profile.profile, specialization: e.target.value } })} /></Field>
          <Field label="Hospital"><input className={inputClass} value={profile?.profile?.hospital || ""} onChange={e => setProfile({ ...profile, profile: { ...profile.profile, hospital: e.target.value } })} /></Field>
          <Button onClick={saveProfile}>Save profile</Button>
        </Card>
        <Card>
          <h2 className="mb-3 font-semibold">Add note</h2>
          <form onSubmit={addNote} className="space-y-3">
            <Field label="Patient"><select className={inputClass} value={pid} onChange={e => setPid(e.target.value)} required><option value="">Select…</option>{patients.map(p => <option key={p.patient_id} value={p.patient_id}>{p.name || p.patient_code}</option>)}</select></Field>
            <Field label="Title"><input className={inputClass} value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))} required /></Field>
            <Field label="Date"><input className={inputClass} type="date" value={form.consultation_date} onChange={e => setForm(f => ({ ...f, consultation_date: e.target.value }))} /></Field>
            <Field label="Notes"><textarea className={inputClass} value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} /></Field>
            <Button type="submit">Add note</Button>
          </form>
        </Card>
      </div>
      {msg && <p className="mt-3 text-sm text-teal-600">{msg}</p>}
    </div>
  );
}
