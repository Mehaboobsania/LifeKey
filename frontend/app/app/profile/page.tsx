"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

export default function ProfilePage() { return <RequireAuth roles={["patient"]}><AppShell><Profile /></AppShell></RequireAuth>; }

function Profile() {
  const [p, setP] = useState<any>(null); const [msg, setMsg] = useState("");
  useEffect(() => { api.myProfile().then(setP); }, []);
  if (!p) return <Card>Loading…</Card>;
  const set = (k: string, v: any) => setP((x: any) => ({ ...x, [k]: v }));

  async function save() { await api.updateProfile(p); setMsg("Saved."); }

  return (
    <div>
      <PageHeader title="Patient profile" subtitle="Your medical identity. Blood group flagged unverified if changed." />
      <Card className="max-w-2xl space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="First name"><input className={inputClass} value={p.first_name} onChange={e => set("first_name", e.target.value)} /></Field>
          <Field label="Last name"><input className={inputClass} value={p.last_name} onChange={e => set("last_name", e.target.value)} /></Field>
          <Field label="Date of birth"><input className={inputClass} type="date" value={p.date_of_birth || ""} onChange={e => set("date_of_birth", e.target.value)} /></Field>
          <Field label="Gender"><input className={inputClass} value={p.gender} onChange={e => set("gender", e.target.value)} /></Field>
          <Field label="Blood group"><input className={inputClass} value={p.blood_group} onChange={e => set("blood_group", e.target.value)} /></Field>
          <Field label="Blood group verified"><input className={inputClass} value={p.blood_group_verified ? "yes" : "no (unverified)"} readOnly /></Field>
          <Field label="Phone"><input className={inputClass} value={p.phone} onChange={e => set("phone", e.target.value)} /></Field>
          <Field label="Email"><input className={inputClass} value={p.email} onChange={e => set("email", e.target.value)} /></Field>
          <Field label="City"><input className={inputClass} value={p.city} onChange={e => set("city", e.target.value)} /></Field>
          <Field label="Country"><input className={inputClass} value={p.country} onChange={e => set("country", e.target.value)} /></Field>
        </div>
        <h3 className="font-semibold">Emergency contact</h3>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Name"><input className={inputClass} value={p.emergency_contact_name} onChange={e => set("emergency_contact_name", e.target.value)} /></Field>
          <Field label="Phone"><input className={inputClass} value={p.emergency_contact_phone} onChange={e => set("emergency_contact_phone", e.target.value)} /></Field>
          <Field label="Relation"><input className={inputClass} value={p.emergency_contact_relation} onChange={e => set("emergency_contact_relation", e.target.value)} /></Field>
        </div>
        <p className="text-xs text-slate-500">Patient code: {p.patient_code}</p>
        <Button onClick={save}>Save</Button> {msg && <span className="text-sm text-teal-600">{msg}</span>}
      </Card>
    </div>
  );
}
