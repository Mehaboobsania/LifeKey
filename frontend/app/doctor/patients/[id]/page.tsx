"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Button, Card, Disclaimer, PageHeader, verificationTone } from "@/components/ui";
import { api } from "@/lib/api";

export default function PatientDetail({ params }: { params: { id: string } }) {
  return <RequireAuth roles={["doctor"]}><AppShell><Detail id={params.id} /></AppShell></RequireAuth>;
}

function Detail({ id }: { id: string }) {
  const [tl, setTl] = useState<any[]>([]); const [meds, setMeds] = useState<any[]>([]); const [allergies, setAllergies] = useState<any[]>([]); const [docs, setDocs] = useState<any[]>([]); const [brief, setBrief] = useState<any>(null);

  useEffect(() => {
    api.timeline({ patient_id: id }).then(setTl).catch(() => {});
    api.medications(id).then(setMeds).catch(() => {});
    api.allergies(id).then(setAllergies).catch(() => {});
    api.documents(id).then(setDocs).catch(() => {});
  }, [id]);

  return (
    <div>
      <PageHeader title="Patient history" subtitle={`Patient ${id}`} action={<Button onClick={async () => setBrief(await api.createBrief(id))}>Generate context brief</Button>} />
      <Disclaimer />
      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card><h2 className="font-semibold">Allergies</h2><ul className="mt-2 text-sm">{allergies.map((a: any) => <li key={a.id}>{a.allergen} {a.reaction}</li>)}{!allergies.length && <li className="text-slate-500">Not documented</li>}</ul></Card>
        <Card><h2 className="font-semibold">Medications</h2><ul className="mt-2 text-sm">{meds.map((m: any) => <li key={m.id}>{m.name} {m.dosage} {m.frequency} <Badge tone={verificationTone(m.verification_status)}>{m.verification_status}</Badge></li>)}{!meds.length && <li className="text-slate-500">Not documented</li>}</ul></Card>
        <Card><h2 className="font-semibold">Documents</h2><ul className="mt-2 text-sm">{docs.map((d: any) => <li key={d.id}>{d.title} · {d.doc_type}</li>)}{!docs.length && <li className="text-slate-500">None</li>}</ul></Card>
        <Card><h2 className="font-semibold">Medical timeline</h2><ul className="mt-2 max-h-72 space-y-1 overflow-auto text-sm">{tl.map((e: any) => <li key={e.id}><span className="text-slate-400">{e.event_date || "n/a"}</span> {e.title} <Badge tone={verificationTone(e.verification_status)}>{e.verification_status}</Badge></li>)}{!tl.length && <li className="text-slate-500">No events</li>}</ul></Card>
      </div>
      {brief && <Card className="mt-4"><h2 className="font-semibold">Context brief</h2><pre className="mt-2 max-h-96 overflow-auto rounded-lg bg-slate-50 p-2 text-xs">{JSON.stringify(brief.content, null, 2)}</pre></Card>}
    </div>
  );
}
