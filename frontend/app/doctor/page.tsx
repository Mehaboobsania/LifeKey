"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Card, Disclaimer, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function DoctorHome() { return <RequireAuth roles={["doctor"]}><AppShell><Doctor /></AppShell></RequireAuth>; }

function Doctor() {
  const [me, setMe] = useState<any>(null); const [patients, setPatients] = useState<any[]>([]);
  useEffect(() => { api.doctorMe().then(setMe).catch(() => {}); api.authorisedPatients().then(setPatients).catch(() => {}); }, []);
  return (
    <div>
      <PageHeader title="Doctor workspace" subtitle="Authorised patients only. You see nothing without patient consent." />
      <Disclaimer />
      <div className="mt-5 grid gap-4 lg:grid-cols-3">
        <Card><h2 className="font-semibold">Profile</h2><p className="mt-2 text-sm">{me?.user?.full_name}</p><p className="text-xs text-slate-500">{me?.profile?.specialization || "—"} · {me?.profile?.hospital || "—"} · {me?.profile?.verified ? "verified" : "unverified"}</p><Link href="/doctor/notes" className="mt-2 inline-block text-sm text-lavender-600">Manage profile →</Link></Card>
        <Card className="lg:col-span-2"><h2 className="font-semibold">Authorised patients</h2>
          <ul className="mt-2 space-y-1 text-sm">{patients.map(p => <li key={p.patient_id}><Link href={`/doctor/patients/${p.patient_id}`} className="text-lavender-600 underline">{p.name || p.patient_code}</Link> · scope {p.scope?.join(", ")} {p.expires_at ? `· expires ${new Date(p.expires_at).toLocaleDateString()}` : ""}</li>)}{!patients.length && <li className="text-slate-500">No patients have granted you access yet.</li>}</ul>
          <Link href="/doctor/patients" className="mt-2 inline-block text-sm text-lavender-600">All patients →</Link>
        </Card>
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <Link href="/doctor/patients" className="rounded-xl border border-lavender-100 bg-white p-4 text-sm hover:bg-lavender-50">Patient history viewer →</Link>
        <Link href="/doctor/notes" className="rounded-xl border border-lavender-100 bg-white p-4 text-sm hover:bg-lavender-50">Add consultation notes →</Link>
        <Link href="/doctor/prescriptions" className="rounded-xl border border-lavender-100 bg-white p-4 text-sm hover:bg-lavender-50">Add prescription →</Link>
      </div>
    </div>
  );
}
