"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Card, Badge, Disclaimer, PageHeader, verificationTone } from "@/components/ui";
import { api } from "@/lib/api";
import { usePatient } from "@/lib/usePatient";

export default function PatientDashboard() {
  return <RequireAuth roles={["patient"]}><AppShell><Dash /></AppShell></RequireAuth>;
}

function Dash() {
  const { patient } = usePatient();
  const [tl, setTl] = useState<any[]>([]);
  const [conflicts, setConflicts] = useState<number>(0);
  const [completeness, setCompleteness] = useState<any>(null);
  const [notifs, setNotifs] = useState<number>(0);
  const [docs, setDocs] = useState<number>(0);

  useEffect(() => {
    api.timeline().then(setTl).catch(() => {});
    api.conflicts("open").then(c => setConflicts(c.length)).catch(() => {});
    api.completeness().then(setCompleteness).catch(() => {});
    api.notifications().then(n => setNotifs(n.filter((x: any) => !x.is_read).length)).catch(() => {});
    api.documents().then(d => setDocs(d.length)).catch(() => {});
  }, []);

  return (
    <div>
      <PageHeader title={`Hello${patient?.first_name ? ", " + patient.first_name : ""}`} subtitle="Your patient-owned lifelong medical memory." />
      <Disclaimer />
      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Documents" value={docs} href="/app/documents" />
        <Stat label="Timeline events" value={tl.length} href="/app/timeline" />
        <Stat label="Open conflicts" value={conflicts} href="/app/conflicts" tone={conflicts ? "warn" : undefined} />
        <Stat label="Completeness" value={completeness ? `${completeness.completeness_index}%` : "—"} href="/app/completeness" />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card>
          <h2 className="font-semibold">Quick actions</h2>
          <div className="mt-3 flex flex-wrap gap-2">
            <Link href="/app/upload" className="rounded-lg bg-lavender-500 px-3 py-1.5 text-sm text-white">Smart scan upload</Link>
            <Link href="/app/chat" className="rounded-lg border border-lavender-200 px-3 py-1.5 text-sm text-lavender-600">Ask AI</Link>
            <Link href="/app/consult" className="rounded-lg border border-lavender-200 px-3 py-1.5 text-sm text-lavender-600">Consultation</Link>
            <Link href="/app/emergency" className="rounded-lg border border-red-200 px-3 py-1.5 text-sm text-red-700">Emergency QR</Link>
            <Link href="/app/sharing" className="rounded-lg border border-lavender-200 px-3 py-1.5 text-sm text-lavender-600">Sharing</Link>
            <Link href="/app/briefs" className="rounded-lg border border-lavender-200 px-3 py-1.5 text-sm text-lavender-600">Context brief</Link>
          </div>
        </Card>
        <Card className="lg:col-span-2">
          <h2 className="font-semibold">Recent timeline</h2>
          <ul className="mt-3 space-y-2">
            {tl.slice(0, 6).map((e: any) => (
              <li key={e.id} className="flex items-center justify-between text-sm">
                <span><span className="text-slate-500">{e.event_date || "n/a"}</span> · {e.title}</span>
                <Badge tone={verificationTone(e.verification_status)}>{e.verification_status}</Badge>
              </li>
            ))}
            {!tl.length && <li className="text-sm text-slate-500">No events yet. Add one or upload a document.</li>}
          </ul>
          <Link href="/app/timeline" className="mt-3 inline-block text-sm text-lavender-600">View timeline →</Link>
        </Card>
      </div>
      {notifs > 0 && <Card className="mt-4"><p className="text-sm">You have {notifs} unread notification(s). <Link href="/app/notifications" className="text-lavender-600 underline">View</Link></p></Card>}
    </div>
  );
}

function Stat({ label, value, href, tone }: any) {
  return <Link href={href}><Card className="transition hover:bg-lavender-50"><p className="text-sm text-slate-500">{label}</p><p className={`mt-1 text-2xl font-semibold ${tone === "warn" ? "text-amber-600" : "text-slate-800"}`}>{value}</p></Card></Link>;
}
