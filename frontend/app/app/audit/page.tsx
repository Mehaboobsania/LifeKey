"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Card, Disclaimer, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function AuditPage() { return <RequireAuth roles={["patient"]}><AppShell><Audit /></AppShell></RequireAuth>; }

function Audit() {
  const [events, setEvents] = useState<any[]>([]); const [access, setAccess] = useState<any[]>([]);
  useEffect(() => { api.audit().then(setEvents); api.accessHistory().then(setAccess).catch(() => {}); }, []);
  return (
    <div>
      <PageHeader title="Audit history" subtitle="Who accessed which records and when." />
      <Disclaimer />
      <Card className="mt-4"><h2 className="font-semibold">Access history</h2>
        <ul className="mt-2 space-y-1 text-sm">{access.map((e: any) => <li key={e.id}>{new Date(e.created_at).toLocaleString()} · <strong>{e.actor_name || e.actor_role || "system"}</strong> · {e.action} · {e.resource_type}</li>)}{!access.length && <li className="text-slate-500">No access events.</li>}</ul>
      </Card>
      <Card className="mt-4"><h2 className="font-semibold">All events</h2>
        <div className="mt-2 max-h-[60vh] overflow-auto"><table className="w-full text-left text-xs"><thead><tr className="text-slate-500"><th className="py-1">Time</th><th>Actor</th><th>Role</th><th>Action</th><th>Resource</th><th>OK</th></tr></thead>
          <tbody>{events.map((e: any) => <tr key={e.id} className="border-t border-lavender-50"><td className="py-1">{new Date(e.created_at).toLocaleString()}</td><td>{e.actor_name || "—"}</td><td>{e.actor_role || "—"}</td><td>{e.action}</td><td>{e.resource_type}</td><td>{e.success ? <Badge tone="success">yes</Badge> : <Badge tone="danger">no</Badge>}</td></tr>)}</tbody></table></div>
      </Card>
    </div>
  );
}
