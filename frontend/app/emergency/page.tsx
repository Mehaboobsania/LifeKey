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
// Scanning a valid QR shows a basic, patient-controlled public emergency snapshot
// (allergies, current/recent medicines, conditions, blood group, warnings, contact)
// even without an account or PIN. Every view is logged and the patient can turn it
// off. Opening the fuller restricted emergency profile has two ways in:
//  1) Break-glass (no account): the responder must have the patient's QR link
//     AND the patient's personal emergency PIN, plus their name, a reason and an
//     explicit attestation. Wrong PINs are counted and temporarily lock PIN access.
//  2) Signed-in emergency professional (emergency_medical / doctor / administrator).
// Every session is restricted to the minimum-necessary profile, short-lived,
// revocable by the patient, audited, and the patient is notified.
export default function EmergencyPortal() {
  const { user, loading, login, logout } = useAuth();
  const [gateMode, setGateMode] = useState<"pin" | "account">("pin");
  const [token, setToken] = useState("");
  const [reason, setReason] = useState("");
  const [resolved, setResolved] = useState<any>(null);
  const [autoResolving, setAutoResolving] = useState(false);
  const [profile, setProfile] = useState<any>(null);
  const [snapshot, setSnapshot] = useState<any>(null);
  const [snapshotErr, setSnapshotErr] = useState("");
  const [err, setErr] = useState("");
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState("");
  const [busy, setBusy] = useState(false);

  // Break-glass (no account) form state
  const [responderName, setResponderName] = useState("");
  const [responderOrg, setResponderOrg] = useState("");
  const [pin, setPin] = useState("");
  const [attest, setAttest] = useState(false);

  // Sign-in form state for the account gate
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loginErr, setLoginErr] = useState("");
  const [loginBusy, setLoginBusy] = useState(false);

  // Signed-in professional lookup (QR code/link unavailable)
  const [lookupQ, setLookupQ] = useState("");
  const [lookupDob, setLookupDob] = useState("");
  const [lookupRes, setLookupRes] = useState<any>(null);
  const [lookupErr, setLookupErr] = useState("");
  const [lookupBusy, setLookupBusy] = useState(false);

  // Allow token from URL ?token= (from scanning the patient's QR code) and
  // resolve the identity + basic public emergency snapshot automatically so a
  // bystander immediately sees allergies/medicines/conditions if the patient
  // enabled the snapshot. The fuller emergency profile still requires a verified,
  // reasoned, logged emergency request.
  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get("token");
    if (!t) return;
    setToken(t);
    let alive = true;
    setAutoResolving(true);
    (async () => {
      try {
        const r = await api.emergencyResolve(t.trim());
        if (!alive) return;
        setResolved(r); setErr("");
        if (r.method === "qr") {
          try {
            const s = await api.emergencyPublicSnapshot(t.trim());
            if (alive) { setSnapshot(s); setSnapshotErr(""); }
          } catch (ex: any) {
            if (alive) { setSnapshot(null); setSnapshotErr(ex.message || "Could not load the emergency snapshot."); }
          }
        }
      } catch (ex: any) {
        if (alive) setErr(ex.message || "This QR link is invalid, revoked, or has expired.");
      } finally {
        if (alive) setAutoResolving(false);
      }
    })();
    return () => { alive = false; };
  }, []);

  function resetPortalState() {
    setResolved(null); setProfile(null); setSessionToken(null); setExpiresAt("");
    setReason(""); setErr(""); setPin("");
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
    resetPortalState(); setLoginErr(""); setAttest(false);
    logout();
  }

  async function resolve() {
    setErr(""); setResolved(null); setSnapshot(null); setSnapshotErr("");
    try {
      const r = await api.emergencyResolve(token.trim());
      setResolved(r);
      if (r.method === "qr") {
        try { setSnapshot(await api.emergencyPublicSnapshot(token.trim())); }
        catch (ex: any) { setSnapshotErr(ex.message || "Could not load the emergency snapshot."); }
      }
    } catch (ex: any) { setErr(ex.message); }
  }

  async function onBreakGlass(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      const s = await api.emergencyBreakGlass({
        token: token.trim(), pin: pin.trim(),
        responder_name: responderName.trim(), responder_organisation: responderOrg.trim(),
        reason: reason.trim(), attestation: attest,
      });
      setSessionToken(s.session_token); setExpiresAt(s.expires_at);
      const p = await api.emergencyProfile(s.session_token);
      setProfile(p.profile);
      setPin("");
    } catch (ex: any) { setErr(ex.message); }
    finally { setBusy(false); }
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

  function endSession() {
    resetPortalState(); setResolved(null);
  }

  async function onLookup(e: React.FormEvent) {
    e.preventDefault(); setLookupErr(""); setLookupRes(null); setLookupBusy(true);
    try { setLookupRes(await api.emergencyLookup(lookupQ.trim(), lookupDob.trim())); }
    catch (ex: any) { setLookupErr(ex.message || "Search failed."); }
    finally { setLookupBusy(false); }
  }

  async function pickLookupPatient(code: string) {
    setErr(""); setResolved(null); setProfile(null); setSnapshot(null); setSnapshotErr(""); setToken(code);
    try { setResolved(await api.emergencyResolve(code)); }
    catch (ex: any) { setErr(ex.message); }
    if (typeof window !== "undefined") window.scrollTo({ top: 0, behavior: "smooth" });
  }

  if (loading) {
    return <main className="flex min-h-[60vh] items-center justify-center"><Spinner /></main>;
  }

  // -------- 1. Not signed in: public emergency entry point. --------
  // A valid QR token shows the patient-controlled basic public snapshot (allergies,
  // medicines, conditions, blood group, contact). The fuller restricted emergency
  // profile still requires the emergency PIN (or a signed-in emergency account).
  if (!user) {
    const pinLooksValid = (attest && token.trim().length >= 8 && responderName.trim().length >= 2
      && reason.trim().length >= 3 && /^\d{4,8}$/.test(pin.trim()) && !busy);
    const fullSessionOpen = Boolean(profile && sessionToken);
    return (
      <main className="mx-auto max-w-2xl px-4 py-10">
        <div className="mb-5">
          <Link href="/" className="text-sm text-lavender-600 underline">← Back to LIFEKEY home</Link>
        </div>
        <h1 className="mb-1 text-2xl font-semibold text-red-700">🚨 LIFEKEY Emergency Access</h1>
        <p className="mb-4 text-sm text-slate-600">
          For people helping a patient in an emergency. <strong>Scanning a patient&apos;s QR shows a basic emergency snapshot if the patient enabled it</strong>{" "}
          (allergies, current/recent medicines, conditions, blood group, warnings, emergency contact) — no account or PIN needed, and every view is logged.{" "}
          Opening the fuller restricted emergency profile requires the patient&apos;s emergency PIN or a signed-in emergency professional account; that
          session expires after a short time, is recorded in the patient&apos;s audit history, and the patient is notified.
        </p>
        <p className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          <strong>Life-threatening emergency?</strong> Call your local emergency number immediately. LIFEKEY does not replace emergency services.
        </p>

        {!fullSessionOpen && snapshot?.available && snapshot.profile && (
          <PublicSnapshotCard snapshot={snapshot} />
        )}
        {!fullSessionOpen && snapshot && snapshot.available === false && (
          <p className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            {snapshot.message || "This patient has turned off the public emergency snapshot. Use the emergency PIN or a signed-in emergency professional account."}
          </p>
        )}
        {!fullSessionOpen && snapshotErr && !err && (
          <p role="status" className="mb-4 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-600">{snapshotErr}</p>
        )}

        {profile && sessionToken ? (
          <EmergencyProfileCard
            profile={profile} expiresAt={expiresAt} err={err}
            onReload={reload} onEnd={endSession}
            sessionLabel="Emergency PIN access (no LIFEKEY account) — you are not signed in. Closing this page or ending the session removes access."
          />
        ) : (
          <Card>
            <div className="mb-4 grid grid-cols-2 gap-2 rounded-lg bg-slate-100 p-1 text-sm" role="tablist" aria-label="Emergency access method">
              <button type="button" role="tab" aria-selected={gateMode === "pin"}
                onClick={() => { setGateMode("pin"); setErr(""); setLoginErr(""); }}
                className={`rounded-md px-3 py-2 font-medium ${gateMode === "pin" ? "bg-white text-red-700 shadow-sm" : "text-slate-600 hover:text-slate-800"}`}>
                I don&apos;t have an account
              </button>
              <button type="button" role="tab" aria-selected={gateMode === "account"}
                onClick={() => { setGateMode("account"); setErr(""); setLoginErr(""); }}
                className={`rounded-md px-3 py-2 font-medium ${gateMode === "account" ? "bg-white text-red-700 shadow-sm" : "text-slate-600 hover:text-slate-800"}`}>
                Emergency professional account
              </button>
            </div>

            {gateMode === "pin" ? (
              <>
                <h2 className="font-semibold">Use the patient&apos;s emergency PIN</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Works without a LIFEKEY account. You need the patient&apos;s <strong>QR link</strong> (from their phone or card, filled in below)
                  or the <strong>patient code printed on their emergency card</strong>, <strong>and</strong> the personal emergency PIN they chose.
                  The PIN is never printed on the QR code or card. Wrong PIN attempts are logged, and after 5 wrong tries PIN access locks for 15 minutes.
                </p>
                <form onSubmit={onBreakGlass} className="mt-4 space-y-3">
                  <Field label="Patient QR link, token, or printed patient code">
                    <div className="flex gap-2">
                      <input className={inputClass} value={token} onChange={e => { setToken(e.target.value); setResolved(null); setSnapshot(null); setSnapshotErr(""); }}
                        placeholder="Paste the emergency link/token, or type the code on their card (LK-…)" autoComplete="off" required />
                      <Button type="button" variant="ghost" onClick={resolve} disabled={!token.trim()}>Check</Button>
                    </div>
                  </Field>
                  {autoResolving && (
                    <p role="status" className="rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-600">
                      Checking QR link and loading emergency snapshot...
                    </p>
                  )}
                  {resolved && (
                    <p className={`rounded-lg px-3 py-2 text-sm ${resolved.pin_enabled ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900"}`}>
                      {resolved.method === "patient_code" ? "Patient code recognised" : "QR valid"} · Patient code <strong>{resolved.patient_code}</strong>.{" "}
                      {resolved.pin_enabled
                        ? "This patient has an emergency PIN. Enter it below."
                        : "This patient has NOT set an emergency PIN. Ask the patient, use a signed-in emergency professional account, or call local emergency services."}
                    </p>
                  )}
                  {!resolved && (
                    <p className="text-xs text-slate-500">
                      No QR to scan? Type the patient code printed on their emergency card. If someone opened the QR with their phone camera, the token is filled in automatically — you do not need to press &ldquo;Check&rdquo; first.
                    </p>
                  )}
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Field label="Your name"><input className={inputClass} value={responderName} onChange={e => setResponderName(e.target.value)} placeholder="e.g. Dr. Rao / Paramedic Kumar" required autoComplete="name" /></Field>
                    <Field label="Organisation / hospital (optional)"><input className={inputClass} value={responderOrg} onChange={e => setResponderOrg(e.target.value)} placeholder="e.g. City Hospital ambulance" autoComplete="organization" /></Field>
                  </div>
                  <Field label="Patient's emergency PIN" hint="4 to 8 digits, given by the patient or on their emergency card">
                    <input className={inputClass} type="password" inputMode="numeric" pattern="\d{4,8}" maxLength={8}
                      value={pin} onChange={e => setPin(e.target.value.replace(/\D/g, "").slice(0, 8))}
                      placeholder="••••" required autoComplete="off" />
                  </Field>
                  <Field label="Emergency reason (required)" hint="e.g. unconscious patient, suspected anaphylaxis, need medications/allergies">
                    <textarea className={`${inputClass} mt-1`} value={reason} onChange={e => setReason(e.target.value)} minLength={3} required />
                  </Field>
                  <label className="flex items-start gap-2 text-xs text-slate-700">
                    <input type="checkbox" className="mt-0.5" checked={attest} onChange={e => setAttest(e.target.checked)} required />
                    <span>I confirm this is a genuine emergency and that I am authorised to provide emergency care to this patient. I understand this access is logged and the patient is notified.</span>
                  </label>
                  {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
                  <Button type="submit" className="w-full" disabled={!pinLooksValid}>{busy ? "Checking…" : "Open emergency profile"}</Button>
                </form>
                <p className="mt-3 text-xs text-slate-500">
                  Have a LIFEKEY emergency account instead?{" "}
                  <button type="button" className="text-lavender-600 underline" onClick={() => { setGateMode("account"); setErr(""); }}>Sign in as an emergency professional</button>.
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  No QR link, no printed card and nobody with the patient has a LIFEKEY account, a link, or the PIN? LIFEKEY cannot safely identify the patient without one of those — call local emergency services. If a hospital has a LIFEKEY emergency account, staff can sign in and find the patient by phone number, patient code, or name + date of birth.
                </p>
              </>
            ) : (
              <>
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
                  No LIFEKEY account?{" "}
                  <button type="button" className="text-lavender-600 underline" onClick={() => { setGateMode("pin"); setErr(""); }}>Use the patient&apos;s emergency PIN</button>.
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Local demo: use the emergency demo account <code>emergency@lifekey.demo</code> / <code>LifekeyDemo123!</code> (synthetic data only).
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Not an emergency professional? <Link href="/login" className="text-lavender-600 underline">Go to the normal login page</Link>.
                </p>
              </>
            )}
          </Card>
        )}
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
            No emergency information has been shown. If you are helping a patient in an emergency, sign out and use the patient&apos;s emergency PIN
            instead (the QR link is kept), or sign in with an emergency account.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={switchAccount}>Sign out and continue</Button>
            <Link href={homeForRole(user.role)} className="inline-flex items-center justify-center rounded-lg border border-lavender-200 bg-white px-4 py-2 text-sm font-medium text-lavender-600 hover:bg-lavender-50">
              Go to my own dashboard
            </Link>
          </div>
        </Card>
      </main>
    );
  }

  // -------- 3. Authenticated emergency professional / doctor / administrator --------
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

      {profile && sessionToken ? (
        <EmergencyProfileCard
          profile={profile} expiresAt={expiresAt} err={err}
          onReload={reload} onEnd={endSession}
          sessionLabel={`Emergency session in progress · expires ${expiresAt ? new Date(expiresAt).toLocaleTimeString() : ""}`}
        >
          <button type="button" className="mt-1 text-xs text-lavender-600 underline" onClick={endSession}>End session and return to the request form</button>
        </EmergencyProfileCard>
      ) : (
        <>
          <Card className="mb-4">
            <h2 className="font-semibold">QR code or link not available? Find the patient</h2>
            <p className="mt-1 text-xs text-slate-500">
              Search by the patient&apos;s registered phone number, by patient code, or by full name together with date of birth.
              This is an identity check only — no medical information is shown until you request access with a reason.
              Every search is logged in the matched patient&apos;s audit history.
            </p>
            <form onSubmit={onLookup} className="mt-3 grid gap-3 sm:grid-cols-[1fr_180px_auto] sm:items-end">
              <Field label="Phone number, patient code, or full name">
                <input className={inputClass} value={lookupQ} onChange={e => setLookupQ(e.target.value)}
                  placeholder="e.g. 9000000000, LK-XXXXXXXXXX, or Ananya Sharma" required autoComplete="off" />
              </Field>
              <Field label="Date of birth (name search)">
                <input className={inputClass} type="date" value={lookupDob} onChange={e => setLookupDob(e.target.value)} />
              </Field>
              <Button type="submit" disabled={lookupBusy || lookupQ.trim().length < 2}>{lookupBusy ? "Searching…" : "Search"}</Button>
            </form>
            {lookupErr && <p role="alert" className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{lookupErr}</p>}
            {lookupRes && (lookupRes.results?.length ? (
              <ul className="mt-3 space-y-2">
                {lookupRes.results.map((r: any) => (
                  <li key={r.patient_code} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-lavender-100 p-2 text-sm">
                    <span>
                      <strong>{r.name}</strong> · Patient code {r.patient_code}
                      {r.date_of_birth ? ` · Born ${r.date_of_birth}` : " · date of birth not recorded"}
                      <br />
                      <span className="text-xs text-slate-500">{r.pin_enabled ? "Emergency PIN enabled" : "No emergency PIN set"}</span>
                    </span>
                    <Button type="button" variant="ghost" onClick={() => pickLookupPatient(r.patient_code)}>Use this patient</Button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
                No matching patient found. Check the spelling/date of birth, or try their phone number or patient code. If you still cannot identify the patient, call local emergency services.
              </p>
            ))}
          </Card>

          <Card>
            <Field label="Scan QR, paste token/link, or enter patient code">
              <input className={inputClass} value={token} onChange={e => { setToken(e.target.value); setResolved(null); }} placeholder="Emergency token, link, or LK-… patient code" />
            </Field>
            <div className="mt-2"><Button onClick={resolve} disabled={!token.trim()}>Resolve identity</Button></div>
            {resolved && <p className="mt-2 rounded-lg bg-slate-50 p-2 text-sm">Resolved patient code <strong>{resolved.patient_code}</strong>. {resolved.message}</p>}

            <Field label="Emergency access reason (required)" hint="e.g. unconscious patient, suspected anaphylaxis, need medications/allergies">
              <textarea className={inputClass + " mt-1"} value={reason} onChange={e => setReason(e.target.value)} minLength={3} />
            </Field>
            <div className="mt-2"><Button onClick={requestAccess} disabled={!resolved || reason.trim().length < 3 || busy}>{busy ? "Requesting…" : "Request time-limited emergency access"}</Button></div>
            {err && <p role="alert" className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
          </Card>
        </>
      )}
    </main>
  );
}

function EmergencyProfileCard({ profile, expiresAt, err, onReload, onEnd, sessionLabel, children }: {
  profile: any; expiresAt: string; err: string;
  onReload: () => void; onEnd: () => void; sessionLabel: string;
  children?: React.ReactNode;
}) {
  return (
    <Card className="border-red-200">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold text-red-700">Emergency profile</h2>
        <Badge tone="danger">access expires {expiresAt ? new Date(expiresAt).toLocaleTimeString() : ""}</Badge>
      </div>
      <p className="mt-1 text-xs text-slate-500">{sessionLabel}</p>
      <div className="mt-1 flex flex-wrap items-center gap-3">
        <button type="button" className="text-xs text-lavender-600 underline" onClick={onReload}>Refresh</button>
        {children || <button type="button" className="text-xs text-lavender-600 underline" onClick={onEnd}>End session</button>}
      </div>
      {err && <p role="alert" className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}

      <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm">
        <p className="font-semibold text-slate-800">{profile.name}</p>
        <p className="text-xs text-slate-500">
          Patient code {profile.patient_code}{profile.date_of_birth ? ` · Born ${profile.date_of_birth}` : ""}
        </p>
      </div>

      <Section title="⚠ Important warnings">{profile.important_warnings?.length ? <ul className="list-disc pl-5">{profile.important_warnings.map((w: string, i: number) => <li key={i}>{w}</li>)}</ul> : <p>None documented</p>}</Section>
      <Section title="Blood group">{profile.blood_group || "Not documented"} {profile.blood_group ? (profile.blood_group_verified ? "(verified)" : "(unverified)") : ""}</Section>
      <Section title="Allergies & reactions">{profile.allergies?.length ? <ul className="list-disc pl-5">{profile.allergies.map((a: any, i: number) => <li key={i}>{a.allergen} {a.reaction} {a.severity}</li>)}</ul> : <p>Not documented</p>}</Section>
      <Section title="Current & recent medications">{profile.current_and_recent_medications?.length ? <ul className="list-disc pl-5">{profile.current_and_recent_medications.map((m: any, i: number) => <li key={i}>{m.name} {m.dosage} {m.frequency} [{m.status}]</li>)}</ul> : <p>Not documented</p>}</Section>
      <Section title="Documented conditions">{profile.documented_conditions?.length ? <ul className="list-disc pl-5">{profile.documented_conditions.map((c: any, i: number) => <li key={i}>{c.name}</li>)}</ul> : <p>Not documented</p>}</Section>
      <Section title="Previous surgeries">{profile.previous_surgeries?.length ? <ul className="list-disc pl-5">{profile.previous_surgeries.map((s: any, i: number) => <li key={i}>{s.title} {s.date}</li>)}</ul> : <p>Not documented</p>}</Section>
      <Section title="Emergency contacts">{profile.emergency_contacts?.length ? <ul className="list-disc pl-5">{profile.emergency_contacts.map((c: any, i: number) => <li key={i}>{c.name} {c.phone} ({c.relation})</li>)}</ul> : <p>Not documented</p>}</Section>
      {profile.unresolved_information && <Section title="Unresolved information">{profile.unresolved_information}</Section>}
      <p className="mt-3 text-xs text-slate-500">{profile.not_documented_note}</p>
      <p className="mt-1 text-xs text-slate-500">{profile.connectivity_fallback}</p>
    </Card>
  );
}

function PublicSnapshotCard({ snapshot }: { snapshot: any }) {
  const p = snapshot.profile || {};
  return (
    <Card className="mb-4 border-red-300">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold text-red-700">🚨 Emergency medical snapshot</h2>
        <Badge tone="danger">Shown on QR scan</Badge>
      </div>
      <p className="mt-1 text-xs text-slate-500">
        Basic emergency information the patient chose to share with anyone who scans this QR. You do not need an account or PIN to see this snapshot.
        Every view is logged. It is not the full medical record — verify clinically, and call local emergency services in a life-threatening emergency.
      </p>
      <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm">
        <p className="font-semibold text-slate-800">{p.name}</p>
        <p className="text-xs text-slate-500">
          Patient code {p.patient_code}{p.date_of_birth ? ` · Born ${p.date_of_birth}` : ""}
        </p>
      </div>
      <Section title="⚠ Important warnings">
        {p.important_warnings?.length ? <ul className="list-disc pl-5">{p.important_warnings.map((w: string, i: number) => <li key={i}>{w}</li>)}</ul> : <p>None documented</p>}
      </Section>
      <Section title="Blood group">
        {p.blood_group || "Not documented"} {p.blood_group ? (p.blood_group_verified ? "(verified)" : "(unverified)") : ""}
      </Section>
      <Section title="Allergies & reactions">
        {p.allergies?.length ? <ul className="list-disc pl-5">{p.allergies.map((a: any, i: number) => <li key={i}>{[a.allergen, a.reaction, a.severity].filter(Boolean).join(" · ")}</li>)}</ul> : <p>Not documented</p>}
      </Section>
      <Section title="Current & recent medications">
        {p.current_and_recent_medications?.length ? <ul className="list-disc pl-5">{p.current_and_recent_medications.map((m: any, i: number) => <li key={i}>{[m.name, m.dosage, m.frequency, m.status ? `[${m.status}]` : ""].filter(Boolean).join(" ")}</li>)}</ul> : <p>Not documented</p>}
      </Section>
      <Section title="Documented conditions">
        {p.documented_conditions?.length ? <ul className="list-disc pl-5">{p.documented_conditions.map((c: any, i: number) => <li key={i}>{[c.name, c.status ? `(${c.status})` : ""].filter(Boolean).join(" ")}</li>)}</ul> : <p>Not documented</p>}
      </Section>
      <Section title="Previous surgeries">
        {p.previous_surgeries?.length ? <ul className="list-disc pl-5">{p.previous_surgeries.map((s: any, i: number) => <li key={i}>{[s.title, s.date ? `(${s.date})` : ""].filter(Boolean).join(" ")}</li>)}</ul> : <p>Not documented</p>}
      </Section>
      <Section title="Emergency contacts">
        {p.emergency_contacts?.length ? <ul className="list-disc pl-5">{p.emergency_contacts.map((c: any, i: number) => <li key={i}>{[c.name, c.phone, c.relation ? `(${c.relation})` : ""].filter(Boolean).join(" ")}</li>)}</ul> : <p>Not documented</p>}
      </Section>
      {p.unresolved_information && <Section title="Unresolved information">{p.unresolved_information}</Section>}
      <p className="mt-3 text-xs text-slate-500">{p.not_documented_note}</p>
      <p className="mt-1 text-xs text-slate-500">{snapshot.note}</p>
    </Card>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <div className="mt-3"><h3 className="font-semibold">{title}</h3><div className="text-sm">{children}</div></div>;
}
