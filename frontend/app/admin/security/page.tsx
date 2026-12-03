"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Card, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function AdminSecurity() { return <RequireAuth roles={["administrator"]}><AppShell><Sec /></AppShell></RequireAuth>; }

function Sec() {
  const [events, setEvents] = useState<any[]>([]);
  useEffect(() => { api.adminSecurityEvents().then(setEvents); }, []);
  return <div><PageHeader title="Security events" subtitle="Failed logins, denied emergency access, revocations, deletion requests." />
    <Card><ul className="space-y-1 text-sm">{events.map((e: any) => <li key={e.id}>{new Date(e.created_at).toLocaleString()} · {e.action} · {e.actor_role || "—"} {e.success ? "" : "· FAILED"}</li>)}{!events.length && <li className="text-slate-500">No security events.</li>}</ul></Card></div>;
}
