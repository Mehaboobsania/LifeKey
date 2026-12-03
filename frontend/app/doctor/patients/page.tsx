"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Card, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function PatientsPage() { return <RequireAuth roles={["doctor"]}><AppShell><Patients /></AppShell></RequireAuth>; }

function Patients() {
  const [patients, setPatients] = useState<any[]>([]);
  useEffect(() => { api.authorisedPatients().then(setPatients); }, []);
  return <div><PageHeader title="Authorised patients" subtitle="Only patients who granted you access." />
    <div className="space-y-2">{patients.map(p => <Card key={p.patient_id}><Link href={`/doctor/patients/${p.patient_id}`} className="font-medium text-lavender-600">{p.name || p.patient_code}</Link><p className="text-xs text-slate-500">scope {p.scope?.join(", ")}{p.expires_at ? ` · expires ${new Date(p.expires_at).toLocaleString()}` : ""}</p></Card>)}{!patients.length && <Card><p className="text-sm text-slate-500">No authorised patients.</p></Card>}</div></div>;
}
