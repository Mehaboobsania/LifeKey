"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Card, Disclaimer, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const LANGS = [["en", "English"], ["te", "Telugu"], ["hi", "Hindi"], ["ur", "Urdu"], ["ta", "Tamil"], ["kn", "Kannada"], ["ml", "Malayalam"], ["bn", "Bengali"]];

export default function SettingsPage() { return <RequireAuth><AppShell><Settings /></AppShell></RequireAuth>; }

function Settings() {
  const { user } = useAuth(); const [lang, setLang] = useState("en"); const [status, setStatus] = useState<any>(null); const [integrations, setIntegrations] = useState<any>(null);
  useEffect(() => { api.aiStatus().then(setStatus).catch(() => {}); api.integrationStatus().then(setIntegrations).catch(() => {}); }, []);
  return (
    <div>
      <PageHeader title="Settings" subtitle="Preferences & honest provider status. No secrets in the browser." />
      <Disclaimer />
      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="font-semibold">Account</h2>
          <Field label="Email"><input className={inputClass} value={user?.email || ""} readOnly /></Field>
          <Field label="Preferred language"><select className={inputClass} value={lang} onChange={e => setLang(e.target.value)}>{LANGS.map(([c, n]) => <option key={c} value={c}>{n}</option>)}</select></Field>
          <p className="text-xs text-slate-500">Role: {user?.role}. Language preference stored per account; app UI English-first with translation support.</p>
        </Card>
        <Card className="space-y-3">
          <h2 className="font-semibold">Consultation privacy</h2>
          <p className="text-sm text-slate-600">Audio retention disabled by default. Capture requires explicit consent. Human interpreter fallback recommended for critical communication.</p>
        </Card>
        <Card><h2 className="font-semibold">AI provider</h2><pre className="mt-2 text-xs">{JSON.stringify(status, null, 2)}</pre><p className="mt-2 text-xs text-slate-500">Configure via backend env (no keys in browser). Local deterministic fallback when no AI key.</p></Card>
        <Card><h2 className="font-semibold">Integrations</h2><pre className="mt-2 max-h-60 overflow-auto text-xs">{JSON.stringify(integrations, null, 2)}</pre></Card>
      </div>
    </div>
  );
}
