"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Button, Card, Field, inputClass, Badge, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { homeForRole, useAuth } from "@/lib/auth";

const EMERGENCY_ROLES = ["emergency_medical", "doctor", "administrator"];

function roleLabel(role: string) {
  return role === "emergency_medical" ? "emergency medical professional"
    : role === "doctor" ? "doctor"
    : role === "administrator" ? "administrator"
    : role.replace(/_/g, " ");
}

// Public entry point for emergency access.
// The page itself shows NO patient data. Only signed-in emergency professionals
// (or doctors / administrators) can resolve a QR token and request a time-limited,
// logged emergency session. Everything else sees a sign-in gate or a clear block.
export default function EmergencyPortal() {
  const { user, loading, login, logout } = useAuth();
  const [token, setToken] = useState("");
  const [reason, setReason] = useState("");
  const [resolved, setResolved] = useState<any>(null);
  const [profile, setProfile] = useState<any>(null);
  const [err, setErr] = useState("");
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState("");
  const [busy, setBusy] = useState(false);

  // Sign-in form state for the public gate
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loginErr, setLoginErr] = useState("");
  const [loginBusy, setLoginBusy] = useState(false);

  // allow token from URL ?token= (from scanning the patient's QR code)
  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get("token");
    if (t) setToken(t);
  }, []);

  function resetPortalState() {
    setResolved(null); setProfile(null); setSessionToken(null); setExpiresAt("");
    setReason(""); setErr("");
  }

  async function onLogin(e: React.FormEvent) {
    e.preventDefault(); setLoginErr(""); setLoginBusy(true);
    try {
      await login(email.trim(), password);
      setPassword("");
    } catch (ex: any) {
      setLoginErr(ex.message || "Sign-in failed. Check your email and password.");
    } finally { setLoginBusy(false); }
  }

  function switchAccount() {
    resetPortalState(); setLoginErr("");
    logout();
  }

  if (loading) {
    return <main className="flex min-h-[60vh] items-center justify-center"><Spinner /></main>;
  }

  // -------- 1. Not signed in: gate. No patient data is loaded or shown. --------
  if (!user) {
    return (
      <main className="mx-auto max-w-xl px-4 py-10">
        <div className="mb-5">
          <Link href="/" className="text-sm text-lavender-600 underline">← Back to LIFEKEY home</Link>
        </div>
        <h1 className="mb-1 text-2xl font-semibold text-red-700">🚨 LIFEKEY Emergency Access</h1>
        <p className="mb-4 text-sm text-slate-600">
          For <strong>emergency medical professionals only</strong>. You must sign in before any emergency information can be requested.
          Scanning a patient&apos;s QR code does not prove you are a clinician and never grants access on its own.
          Every request needs a reason, lasts a short time, is recorded in the patient&apos;s audit history, and the patient is notified.
        </p>

        <Card>
          <h2 className="font-semibold">Sign in as an emergency professional</h2>
          <p className="mt-1 text-xs text-slate-500">
            Use the account issued to you by your hospital or LIFEKEY administrator. Patient, family and caregiver accounts cannot use this portal.
          </p>
          <form onSubmit={onLogin} className="mt-4 space-y-3">
            <Field label="Work email">
              <input className={inputClass} type="email" value={email} onChange={e => setEmail(e.target.value)} required autoComplete="username" placeholder="name@hospital.org" />
            </Field>
            <Field label="Password">
              <input className={inputClass} type="password" value={password} onChange={e => setPassword(e.target.value)} required autoComplete="current-password" />
            </Field>
            {loginErr && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{loginErr}</p>}
            <Button type="submit" className="w-full" disabled={loginBusy}>{loginBusy ? "Signing in…" : "Sign in to continue"}</Button>
          </form>
          <p className="mt-3 text-xs text-slate-500">
            Local demo: use the emergency demo account <code>emergency@lifekey.demo</code> / <code>LifekeyDemo123!</code> (synthetic data only).
          </p>
          <p className="mt-2 text-xs text-slate-500">
            Not an emergency professional? <Link href="/login" className="text-lavender-600 underline">Go to the normal login page</Link>.
          </p>
        </Card>
      </main>
    );
  }

  // -------- 2. Signed in with the wrong role: block, never redirect to data. --------
  if (!EMERGENCY_ROLES.includes(user.role)) {
    return (
      <main className="mx-auto max-w-xl px-4 py-10">
        <div className="mb-5">
          <Link href="/" className="text-sm text-lavender-600 underline">← Back to LIFEKEY home</Link>
        </div>
        <h1 className="mb-1 text-2xl font-semibold text-red-700">🚨 LIFEKEY Emergency Access</h1>
        <Card className="mt-4 border-amber-200 bg-amber-50">
          <h2 className="font-semibold text-amber-900">This account cannot use emergency access</h2>
          <p className="mt-2 text-sm text-amber-900">
            You are signed in as <strong>{user.full_name}</strong> ({roleLabel(user.role)}).
            Emergency access is only available to authenticated emergency medical professionals, doctors and administrators.
          </p>
          <p className="mt-2 text-sm text-amber-900">
            If you are an emergency professional, sign out of this account and sign in with your emergency account. No emergency information has been shown.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={switchAccount}>Sign out and use an emergency account</Button>
            <Link href={homeForRole(user.role)} className="inline-flex items-center justify-center rounded-lg border border-lavender-200 bg-white px-4 py-2 text-sm font-medium text-lavender-600 hover:bg-lavender-50">
              Go to my own dashboard
            </Link>
          </div>
        </Card>
      </main>
    );
  }

  // -------- 3. Authenticated emergency professional / doctor / administrator --------
  async function resolve() {
    setErr(""); setResolved(null);
    try { setResolved(await api.emergencyResolve(token.trim())); }
    catch (ex: any) { setErr(ex.message); }
  }

  async function requestAccess() {
    setErr("");
    setBusy(true);
    try {
      const s = await api.emergencyRequestAccess({ token: token.trim(), reason, professional_name: "" });
      setSessionToken(s.session_token); setExpiresAt(s.expires_at);
      const p = await api.emergencyProfile(s.session_token);
      setProfile(p.profile);
    } catch (ex: any) { setErr(ex.message); }
    finally { setBusy(false); }
  }

  async function reload() {
    if (!sessionToken) return;
    setErr("");
    try { const p = await api.emergencyProfile(sessionToken); setProfile(p.profile); }
    catch (ex: any) { setErr(ex.message); setProfile(null); }
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
        <span>
          Signed in as <strong className="text-slate-700">{user.full_name}</strong> · {roleLabel(user.role)}
        </span>
        <button type="button" onClick={switchAccount} className="rounded-lg border border-lavender-200 px-2.5 py-1 text-lavender-600 hover:bg-lavender-50">
          Sign out / switch account
        </button>
      </div>
      <h1 className="mb-1 text-2xl font-semibold text-red-700">🚨 LIFEKEY Emergency Access</h1>
      <p className="mb-4 text-sm text-slate-600">Authenticated emergency professionals only. Restricted, minimum-necessary profile. Time-limited. All access logged & patient notified. <strong>A QR scan does not prove you are a doctor.</strong></p>

      <Card>
        <Field label="Scan QR or paste token"><input className={inputClass} value={token} onChange={e => setToken(e.target.value)} placeholder="Emergency token" /></Field>
        <div className="mt-2"><Button onClick={resolve} disabled={!token.trim()}>Resolve identity</Button></div>
        {resolved && <p className="mt-2 rounded-lg bg-slate-50 p-2 text-sm">Resolved patient code <strong>{resolved.patient_code}</strong>. {resolved.message}</p>}

        <Field label="Emergency access reason (required)" hint="e.g. unconscious patient, suspected anaphylaxis, need medications/allergies">
          <textarea className={inputClass + " mt-1"} value={reason} onChange={e => setReason(e.target.value)} minLength={3} />
        </Field>
        <div className="mt-2"><Button onClick={requestAccess} disabled={!resolved || reason.trim().length < 3 || busy}>{busy ? "Requesting…" : "Request time-limited emergency access"}</Button></div>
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
