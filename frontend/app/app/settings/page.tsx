"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Card, Disclaimer, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const LANGS = [["en", "English"], ["te", "Telugu"], ["hi", "Hindi"], ["ur", "Urdu"], ["ta", "Tamil"], ["kn", "Kannada"], ["ml", "Malayalam"], ["bn", "Bengali"]];

const STATUS_TONE: Record<string, "success" | "info" | "warn" | "danger" | "default"> = {
  real_local: "success", configured: "info", demo: "warn", unavailable: "danger",
};
const STATUS_LABEL: Record<string, string> = {
  real_local: "real · local", configured: "configured", demo: "demo only", unavailable: "unavailable",
};

export default function SettingsPage() { return <RequireAuth><AppShell><Settings /></AppShell></RequireAuth>; }

function Settings() {
  const { user } = useAuth(); const [lang, setLang] = useState("en"); const [status, setStatus] = useState<any>(null);
  const [integrations, setIntegrations] = useState<any>(null); const [caps, setCaps] = useState<any>(null);
  useEffect(() => {
    api.aiStatus().then(setStatus).catch(() => {});
    api.integrationStatus().then(setIntegrations).catch(() => {});
    api.capabilities().then(setCaps).catch(() => {});
  }, []);

  const rows: Array<[string, any]> = caps ? [
    ["Database", caps.database],
    ["OCR", caps.ocr],
    ["Translation", caps.translation],
    ["Speech-to-text", caps.speech],
    ["Text-to-speech", caps.tts],
    ["AI answers", caps.ai],
    ["Email delivery", caps.email],
    ["ABDM / ABHA (optional connector)", caps.abdm],
    ["Laboratory", caps.laboratory],
    ["File storage", caps.storage],
    ["Phone / QR links", caps.public_url],
  ] : [];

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
        <Card className="lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold">What actually works here</h2>
            {caps && <Badge tone={caps.app?.environment === "production" ? "info" : "default"}>{caps.app?.environment}</Badge>}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Reported live by the backend. &quot;Unavailable&quot; and &quot;demo only&quot; are never presented as real. No secrets are shown.
            LIFEKEY is a personal medical memory, not an ABDM/ABHA portal: ABDM/ABHA is an optional connector, and core features
            work from your own uploads without it.
          </p>
          <div className="mt-3 divide-y divide-slate-100">
            {rows.map(([label, value]) => (
              <div key={label} className="flex flex-wrap items-start gap-2 py-2 text-sm">
                <span className="w-48 shrink-0 font-medium text-slate-700">{label}</span>
                <Badge tone={STATUS_TONE[value?.status] || "default"}>{STATUS_LABEL[value?.status] || value?.status || "unknown"}</Badge>
                <span className="min-w-0 flex-1 text-xs text-slate-600">{value?.detail}</span>
                {value?.remediation && <span className="w-full text-xs text-amber-700">Fix: {value.remediation}</span>}
              </div>
            ))}
            {!rows.length && <p className="py-2 text-sm text-slate-500">Loading capability report…</p>}
          </div>
          {caps?.limits && (
            <p className="mt-2 text-xs text-slate-500">
              Limits: upload {(caps.limits.max_upload_bytes / 1024 / 1024).toFixed(0)} MB · audio {(caps.limits.max_audio_upload_bytes / 1024 / 1024).toFixed(0)} MB · translation {caps.limits.translation_max_chars} chars.
            </p>
          )}
        </Card>
        <Card><h2 className="font-semibold">AI provider</h2><pre className="mt-2 text-xs">{JSON.stringify(status, null, 2)}</pre><p className="mt-2 text-xs text-slate-500">Configure via backend env (no keys in browser). Local grounded retrieval when no AI key.</p></Card>
        <Card><h2 className="font-semibold">Integrations</h2><pre className="mt-2 max-h-60 overflow-auto text-xs">{JSON.stringify(integrations, null, 2)}</pre></Card>
      </div>
    </div>
  );
}
