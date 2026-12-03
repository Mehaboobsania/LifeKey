"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Button, Card, Disclaimer, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

const SCOPES = ["timeline", "documents", "medications", "conditions", "allergies", "labs", "consultations", "summaries", "emergency", "appointments", "provenance", "conflicts", "*"];

export default function SharingPage() { return <RequireAuth roles={["patient"]}><AppShell><Sharing /></AppShell></RequireAuth>; }

function Sharing() {
  const [consents, setConsents] = useState<any[]>([]);
  const [form, setForm] = useState({ grantee_email: "", grantee_role: "doctor", scope: ["timeline"], purpose: "", expires_at: "" });
  const [link, setLink] = useState<any>(null);

  async function reload() { setConsents(await api.listConsent()); }
  useEffect(() => { reload(); }, []);

  function toggleScope(s: string) { setForm(f => ({ ...f, scope: f.scope.includes(s) ? f.scope.filter(x => x !== s) : [...f.scope, s] })); }

  async function grant(e: React.FormEvent) {
    e.preventDefault();
    await api.grantConsent({ ...form, expires_at: form.expires_at || undefined });
    setForm({ grantee_email: "", grantee_role: "doctor", scope: ["timeline"], purpose: "", expires_at: "" });
    reload();
  }

  return (
    <div>
      <PageHeader title="Sharing & consent" subtitle="Grant & revoke access. Record-level + temporary. Backend-enforced." />
      <Disclaimer />
      <Card className="mt-5">
        <h2 className="mb-3 font-semibold">Grant access</h2>
        <form onSubmit={grant} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Grantee email"><input className={inputClass} type="email" value={form.grantee_email} onChange={e => setForm(f => ({ ...f, grantee_email: e.target.value }))} required /></Field>
            <Field label="Role"><select className={inputClass} value={form.grantee_role} onChange={e => setForm(f => ({ ...f, grantee_role: e.target.value }))}><option value="doctor">doctor</option><option value="family_member">family member</option><option value="caregiver">caregiver</option></select></Field>
            <Field label="Purpose"><input className={inputClass} value={form.purpose} onChange={e => setForm(f => ({ ...f, purpose: e.target.value }))} /></Field>
            <Field label="Expires (optional)" hint="Temporary access; empty = no expiry"><input className={inputClass} type="datetime-local" value={form.expires_at} onChange={e => setForm(f => ({ ...f, expires_at: e.target.value }))} /></Field>
          </div>
          <div><p className="mb-1 text-sm font-medium">Scope</p><div className="flex flex-wrap gap-2">{SCOPES.map(s => <label key={s} className="flex items-center gap-1 text-xs"><input type="checkbox" checked={form.scope.includes(s)} onChange={() => toggleScope(s)} />{s}</label>)}</div></div>
          <Button type="submit">Grant access</Button>
        </form>
      </Card>

      <Card className="mt-4">
        <h2 className="mb-3 font-semibold">Expiring sharing link</h2>
        <Button onClick={async () => setLink(await api.makeSharingLink({ scope: ["timeline"], purpose: "temporary share" }))}>Create expiring link</Button>
        {link && <pre className="mt-2 rounded-lg bg-slate-50 p-2 text-xs">{JSON.stringify(link, null, 2)}</pre>}
      </Card>

      <Card className="mt-4">
        <h2 className="mb-3 font-semibold">Active & past grants</h2>
        <ul className="space-y-2">
          {consents.map((c: any) => (
            <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-lavender-100 p-2 text-sm">
              <span>{c.grantee_user_id || c.grantee_role} · scope: {c.scope?.join(", ")} · {c.purpose}<br /><span className="text-xs text-slate-400">{c.status} · expires {c.expires_at || "never"} · granted {new Date(c.granted_at).toLocaleString()}</span></span>
              <span className="flex items-center gap-2"><Badge tone={c.status === "active" ? "success" : "warn"}>{c.status}</Badge>{c.status === "active" && <Button variant="danger" onClick={async () => { await api.revokeConsent(c.id); reload(); }}>Revoke</Button>}</span>
            </li>
          ))}
          {!consents.length && <li className="text-sm text-slate-500">No grants yet.</li>}
        </ul>
      </Card>
      <Card className="mt-4"><p className="text-sm text-slate-500">See <a href="/app/audit" className="text-lavender-600 underline">audit history</a> for who accessed which records and when.</p></Card>
    </div>
  );
}
