"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Card, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function CaregiverHome() { return <RequireAuth roles={["caregiver"]}><AppShell><CaregiverApp /></AppShell></RequireAuth>; }

function CaregiverApp() {
  const [patients, setPatients] = useState<any[]>([]); const [invites, setInvites] = useState<any[]>([]); const [sel, setSel] = useState<string | null>(null);
  const [meds, setMeds] = useState<any[]>([]); const [appts, setAppts] = useState<any[]>([]);
  async function reloadCg() { setPatients(await api.caregiverPatients().catch(() => [])); setInvites(await api.caregiverInvitations().catch(() => [])); }
  useEffect(() => { reloadCg(); }, []);
  useEffect(() => { if (!sel) return; api.medications(sel).then(setMeds).catch(() => {}); api.appointments(sel).then(setAppts).catch(() => {}); }, [sel]);

  return <div><PageHeader title="Caregiver" subtitle="Specifically authorised info. Relevant medication & appointments. Revocable." />
    <div className="grid gap-4 lg:grid-cols-3">
      <Card><h2 className="font-semibold">Assigned patients</h2>
        {invites.length > 0 && <div className="mt-3"><p className="text-sm font-medium">Pending invitations</p><ul className="mt-1 space-y-1 text-sm">{invites.map((i: any) => <li key={i.id} className="flex items-center justify-between"><span>{i.invited_email}</span><button className="rounded-lg bg-lavender-500 px-2 py-1 text-xs text-white" onClick={async () => { await api.acceptCaregiver(i.id); reloadCg(); }}>Accept</button></li>)}</ul></div>}<ul className="mt-2 text-sm">{patients.map(p => <li key={p.patient_id}><button className="text-lavender-600 underline" onClick={() => setSel(p.patient_id)}>{p.name}</button></li>)}{!patients.length && <li className="text-slate-500">No assigned patients.</li>}</ul></Card>
      {sel && <>
        <Card><h2 className="font-semibold">Relevant medications</h2><ul className="mt-2 text-sm">{meds.map((m: any) => <li key={m.id}>{m.name} {m.dosage} {m.frequency}</li>)}{!meds.length && <li className="text-slate-500">Not documented</li>}</ul></Card>
        <Card><h2 className="font-semibold">Appointments</h2><ul className="mt-2 text-sm">{appts.map((a: any) => <li key={a.id}>{a.title} {a.appointment_date || ""}</li>)}{!appts.length && <li className="text-slate-500">None</li>}</ul></Card>
      </>}
    </div></div>;
}

