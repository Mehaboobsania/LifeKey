"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Button, Card, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function AdminUsers() { return <RequireAuth roles={["administrator"]}><AppShell><Users /></AppShell></RequireAuth>; }

function Users() {
  const [users, setUsers] = useState<any[]>([]);
  async function reload() { setUsers(await api.adminUsers()); }
  useEffect(() => { reload(); }, []);
  return <div><PageHeader title="User accounts" subtitle="Manage platform users. No automatic medical access." />
    <div className="space-y-2">{users.map(u => <Card key={u.id}><div className="flex items-center justify-between text-sm"><span>{u.full_name} · {u.email} · {u.role}</span><span className="flex items-center gap-2"><Badge tone={u.is_active ? "success" : "danger"}>{u.is_active ? "active" : "disabled"}</Badge><Button variant="secondary" onClick={async () => { await api.adminSetActive(u.id, !u.is_active); reload(); }}>{u.is_active ? "Disable" : "Enable"}</Button></span></div></Card>)}</div></div>;
}
