"use client";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Field, inputClass, Badge } from "@/components/ui";
import { api } from "@/lib/api";

// Dedicated simplified emergency access experience for emergency medical personnel.
export default function EmergencyPortal() {
  return <RequireAuth roles={["emergency_medical", "doctor", "administrator"]}><EmergencyInner /></RequireAuth>;
}

function EmergencyInner() {
  const [token, setToken] = useState(""); const [reason, setReason] = useState("");
  const [resolved, setResolved] = useState<any>(null); const [profile, setProfile] = useState<any>(null);
  const [err, setErr] = useState(""); const [sessionToken, setSessionToken] = useState<string | null>(null); const [expiresAt, setExpiresAt] = useState("");

  // allow token from URL ?token=
  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get("token");
    if (t) setToken(t);
  }, []);

  async function resolve() { setErr(""); try { setResolved(await api.emergencyResolve(token)); } catch (ex: any) { setErr(ex.message); setResolved(null); } }

  async function requestAccess() {
    setErr("");
    try {
      const s = await api.emergencyRequestAccess({ token, reason, professional_name: "" });
      setSessionToken(s.session_token); setExpiresAt(s.expires_at);
      const p = await api.emergencyProfile(s.session_token);
      setProfile(p.profile);
    } catch (ex: any) { setErr(ex.message); }
  }

  async function reload() { if (sessionToken) { const p = await api.emergencyProfile(sessionToken); setProfile(p.profile); } }

  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="mb-1 text-2xl font-semibold text-red-700">🚨 LIFEKEY Emergency Access</h1>
      <p className="mb-4 text-sm text-slate-600">Authenticated emergency professionals only. Restricted, minimum-necessary profile. Time-limited. All access logged & patient notified. <strong>A QR scan does not prove you are a doctor.</strong></p>

      <Card>
        <Field label="Scan QR or paste token"><input className={inputClass} value={token} onChange={e => setToken(e.target.value)} placeholder="Emergency token" /></Field>
        <div className="mt-2"><Button onClick={resolve}>Resolve identity</Button></div>
        {resolved && <p className="mt-2 rounded-lg bg-slate-50 p-2 text-sm">Resolved patient code <strong>{resolved.patient_code}</strong>. {resolved.message}</p>}

        <Field label="Emergency access reason (required)" hint="e.g. unconscious patient, suspected anaphylaxis, need medications/allergies">
          <textarea className={inputClass + " mt-1"} value={reason} onChange={e => setReason(e.target.value)} minLength={3} />
        </Field>
        <div className="mt-2"><Button onClick={requestAccess} disabled={!resolved || reason.trim().length < 3}>Request time-limited emergency access</Button></div>
        {err && <p role="alert" className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
      </Card>

      {profile && (
        <Card className="mt-4 border-red-200">
          <div className="flex items-center justify-between"><h2 className="text-lg font-semibold text-red-700">Emergency profile</h2><Badge tone="danger">access expires {expiresAt ? new Date(expiresAt).toLocaleTimeString() : ""}</Badge></div>
          <button className="mt-1 text-xs text-lavender-600 underline" onClick={reload}>Refresh</button>

          <Section title="⚠ Important warnings">{profile.important_warnings?.length ? <ul className="list-disc pl-5">{profile.important_warnings.map((w: string, i: number) => <li key={i}>{w}</li>)}</ul> : <p>None documented</p>}</Section>
          <Section title="Allergies & reactions">{profile.allergies?.length ? <ul className="list-disc pl-5">{profile.allergies.map((a: any, i: number) => <li key={i}>{a.allergen} {a.reaction} {a.severity}</li>)}</ul> : <p>Not documented</p>}</Section>
          <Section title="Blood group">{profile.blood_group || "Not documented"} {profile.blood_group_verified ? "(verified)" : "(unverified)"}</Section>
          <Section title="Current & recent medications">{profile.current_and_recent_medications?.length ? <ul className="list-disc pl-5">{profile.current_and_recent_medications.map((m: any, i: number) => <li key={i}>{m.name} {m.dosage} {m.frequency} [{m.status}]</li>)}</ul> : <p>Not documented</p>}</Section>
          <Section title="Documented conditions">{profile.documented_conditions?.length ? <ul className="list-disc pl-5">{profile.documented_conditions.map((c: any, i: number) => <li key={i}>{c.name}</li>)}</ul> : <p>Not documented</p>}</Section>
          <Section title="Previous surgeries">{profile.previous_surgeries?.length ? <ul className="list-disc pl-5">{profile.previous_surgeries.map((s: any, i: number) => <li key={i}>{s.title} {s.date}</li>)}</ul> : <p>Not documented</p>}</Section>
          <Section title="Emergency contacts">{profile.emergency_contacts?.length ? <ul className="list-disc pl-5">{profile.emergency_contacts.map((c: any, i: number) => <li key={i}>{c.name} {c.phone} ({c.relation})</li>)}</ul> : <p>Not documented</p>}</Section>
          {profile.unresolved_information && <Section title="Unresolved information">{profile.unresolved_information}</Section>}
          <p className="mt-3 text-xs text-slate-500">{profile.not_documented_note}</p>
          <p className="mt-1 text-xs text-slate-500">{profile.connectivity_fallback}</p>
        </Card>
      )}
    </main>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <div className="mt-3"><h3 className="font-semibold">{title}</h3><div className="text-sm">{children}</div></div>;
}
