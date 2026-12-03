"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Card, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function AdminHome() { return <RequireAuth roles={["administrator"]}><AppShell><Admin /></AppShell></RequireAuth>; }

function Admin() {
  const [health, setHealth] = useState<any>(null); const [config, setConfig] = useState<any>(null);
  useEffect(() => { api.adminHealth().then(setHealth).catch(() => {}); api.adminConfig().then(setConfig).catch(() => {}); }, []);
  return <div><PageHeader title="Administrator" subtitle="System config, users, health, security. Admins do NOT get automatic medical access." />
    <div className="grid gap-4 lg:grid-cols-2">
      <Card><h2 className="font-semibold">System health</h2><pre className="mt-2 text-xs">{JSON.stringify(health, null, 2)}</pre></Card>
      <Card><h2 className="font-semibold">Configuration (non-secret)</h2><pre className="mt-2 text-xs">{JSON.stringify(config, null, 2)}</pre></Card>
    </div>
    <div className="mt-4 grid gap-3 sm:grid-cols-2"><Link href="/admin/users" className="rounded-xl border border-lavender-100 bg-white p-4 text-sm hover:bg-lavender-50">Manage users →</Link><Link href="/admin/security" className="rounded-xl border border-lavender-100 bg-white p-4 text-sm hover:bg-lavender-50">Security events →</Link></div>
  </div>;
}
