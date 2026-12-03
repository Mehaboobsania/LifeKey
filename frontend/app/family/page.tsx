"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Card, PageHeader, verificationTone } from "@/components/ui";
import { api } from "@/lib/api";

export default function FamilyHome() { return <RequireAuth roles={["family_member"]}><AppShell><FamilyApp /></AppShell></RequireAuth>; }

function FamilyApp() {
  const [patients, setPatients] = useState<any[]>([]); const [invites, setInvites] = useState<any[]>([]); const [sel, setSel] = useState<string | null>(null);
  const [tl, setTl] = useState<any[]>([]); const [meds, setMeds] = useState<any[]>([]); const [appts, setAppts] = useState<any[]>([]);
  async function reloadFam() { setPatients(await api.familyPatients().catch(() => [])); setInvites(await api.familyInvitations().catch(() => [])); }
  useEffect(() => { reloadFam(); }, []);
  useEffect(() => { if (!sel) return; api.timeline({ patient_id: sel }).then(setTl).catch(() => {}); api.medications(sel).then(setMeds).catch(() => {}); api.appointments(sel).then(setAppts).catch(() => {}); }, [sel]);

  return <div><PageHeader title="Family member" subtitle="Only information shared with you. Never unrestricted." />
    <div className="grid gap-4 lg:grid-cols-3">
      <Card><h2 className="font-semibold">Linked patients</h2><ul className="mt-2 text-sm">{patients.map(p => <li key={p.patient_id}><button className="text-lavender-600 underline" onClick={() => setSel(p.patient_id)}>{p.name}</button></li>)}{!patients.length && <li className="text-slate-500">No linked patients.</li>}</ul>
        {invites.length > 0 && <div className="mt-3"><p className="text-sm font-medium">Pending invitations</p><ul className="mt-1 space-y-1 text-sm">{invites.map((i: any) => <li key={i.id} className="flex items-center justify-between"><span>{i.invited_email}</span><button className="rounded-lg bg-lavender-500 px-2 py-1 text-xs text-white" onClick={async () => { await api.acceptFamily(i.id); reloadFam(); }}>Accept</button></li>)}</ul></div>}
      </Card>
      {sel && <>
        <Card><h2 className="font-semibold">Medications</h2><ul className="mt-2 text-sm">{meds.map((m: any) => <li key={m.id}>{m.name} {m.dosage}</li>)}{!meds.length && <li className="text-slate-500">Not documented</li>}</ul></Card>
        <Card><h2 className="font-semibold">Appointments</h2><ul className="mt-2 text-sm">{appts.map((a: any) => <li key={a.id}>{a.title} {a.appointment_date || ""}</li>)}{!appts.length && <li className="text-slate-500">None</li>}</ul></Card>
        <Card className="lg:col-span-3"><h2 className="font-semibold">Shared timeline</h2><ul className="mt-2 space-y-1 text-sm">{tl.map((e: any) => <li key={e.id}><span className="text-slate-400">{e.event_date || "n/a"}</span> {e.title} <Badge tone={verificationTone(e.verification_status)}>{e.verification_status}</Badge></li>)}{!tl.length && <li className="text-slate-500">Nothing shared in scope.</li>}</ul></Card>
      </>}
    </div></div>;
}
