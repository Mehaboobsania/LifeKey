"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Card, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function IdentityPage() { return <RequireAuth roles={["patient"]}><AppShell><Identity /></AppShell></RequireAuth>; }

function Identity() {
  const [id, setId] = useState<any>(null);
  useEffect(() => { api.myIdentity().then(setId); }, []);
  return (
    <div>
      <PageHeader title="Medical identity" subtitle="Unique LIFEKEY identity." />
      <Card className="max-w-xl space-y-2 text-sm">
        <Row k="Patient code" v={id?.patient_code} />
        <Row k="Identity code" v={id?.identity_code} />
        <Row k="Emergency QR" v={id?.emergency_qr?.access_url || "—"} />
        <p className="pt-2 text-slate-500">A secure, unique identity. QR contains only a secure identifier, never raw medical data. Manage emergency QR on the <a href="/app/emergency" className="text-lavender-600 underline">Emergency</a> page.</p>
      </Card>
    </div>
  );
}
function Row({ k, v }: { k: string; v: any }) { return <div className="flex justify-between border-b border-lavender-50 py-1"><span className="text-slate-500">{k}</span><span className="font-mono">{v}</span></div>; }
