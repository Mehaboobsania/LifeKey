"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

export default function FamilyPage() { return <RequireAuth roles={["patient"]}><AppShell><Family /></AppShell></RequireAuth>; }

function Family() {
  const [family, setFamily] = useState<any[]>([]); const [caregivers, setCaregivers] = useState<any[]>([]);
  const [email, setEmail] = useState(""); const [rel, setRel] = useState(""); const [kind, setKind] = useState<"family" | "caregiver">("family");

  async function reload() { setFamily(await api.family().catch(() => [])); setCaregivers(await api.caregivers().catch(() => [])); }
  useEffect(() => { reload(); }, []);

  async function invite(e: React.FormEvent) {
    e.preventDefault();
    if (kind === "family") await api.inviteFamily({ invited_email: email, relationship_type: rel, scope: ["timeline", "medications", "appointments"] });
    else await api.inviteCaregiver({ invited_email: email, relationship_type: rel, scope: ["medications", "appointments"] });
    setEmail(""); setRel(""); reload();
  }

  return (
    <div>
      <PageHeader title="Family & caregivers" subtitle="Manage access. Never unrestricted automatically. Revocable anytime." />
      <Card className="mt-4">
        <h2 className="mb-3 font-semibold">Invite</h2>
        <form onSubmit={invite} className="grid gap-3 sm:grid-cols-3">
          <Field label="Type"><select className={inputClass} value={kind} onChange={e => setKind(e.target.value as any)}><option value="family">Family member</option><option value="caregiver">Caregiver</option></select></Field>
          <Field label="Email"><input className={inputClass} type="email" value={email} onChange={e => setEmail(e.target.value)} required /></Field>
          <Field label="Relationship"><input className={inputClass} value={rel} onChange={e => setRel(e.target.value)} /></Field>
          <div className="sm:col-span-3"><Button type="submit">Send invite</Button></div>
        </form>
      </Card>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card><h2 className="font-semibold">Family members</h2><List rows={family} onRevoke={async id => { await api.revokeFamily(id); reload(); }} /></Card>
        <Card><h2 className="font-semibold">Caregivers</h2><List rows={caregivers} onRevoke={async id => { await api.revokeCaregiver(id); reload(); }} /></Card>
      </div>
      <Card className="mt-4"><p className="text-sm text-slate-500">Family/caregiver appointments & medication info: members with permission can view via their role home. Access history is in your audit log.</p></Card>
    </div>
  );
}

function List({ rows, onRevoke }: { rows: any[]; onRevoke: (id: string) => void }) {
  return <ul className="mt-3 space-y-2 text-sm">
    {rows.map(r => <li key={r.id} className="flex items-center justify-between rounded-lg border border-lavender-100 p-2"><span>{r.invited_email} · {r.relationship_type || ""} · {r.status}</span>{r.status !== "revoked" && <Button variant="danger" onClick={() => onRevoke(r.id)}>Revoke</Button>}</li>)}
    {!rows.length && <li className="text-slate-500">None.</li>}
  </ul>;
}
