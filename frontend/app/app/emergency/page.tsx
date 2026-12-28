"use client";
import { useCallback, useEffect, useState } from "react";
import QRCode from "qrcode";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Disclaimer, Field, PageHeader, Spinner, inputClass } from "@/components/ui";
import { api, downloadWithAuth } from "@/lib/api";
import { emergencyQrUrl, isLoopbackBaseUrl } from "@/lib/qr";

export default function PatientEmergencyPage() {
  return <RequireAuth roles={["patient"]}><AppShell><PatientEmergency /></AppShell></RequireAuth>;
}

function PatientEmergency() {
  const [qr, setQr] = useState<any>(null); const [img, setImg] = useState("");
  const [sessions, setSessions] = useState<any[]>([]); const [preview, setPreview] = useState<any>(null);
  // Emergency PIN (break-glass access for responders with no LIFEKEY account)
  const [pinStatus, setPinStatus] = useState<any>(null);
  const [pinInput, setPinInput] = useState(""); const [pinBusy, setPinBusy] = useState(false);
  const [pinMsg, setPinMsg] = useState(""); const [pinErr, setPinErr] = useState("");
  // Public emergency snapshot shared with anyone who scans the QR (patient-controlled)
  const [snapshotStatus, setSnapshotStatus] = useState<any>(null);
  const [snapshotBusy, setSnapshotBusy] = useState(false);
  const [snapshotMsg, setSnapshotMsg] = useState(""); const [snapshotErr, setSnapshotErr] = useState("");
  const [cardMsg, setCardMsg] = useState(""); const [cardErr, setCardErr] = useState("");
  const [qrErr, setQrErr] = useState("");

  const reload = useCallback(async () => {
    try {
      const q = await api.myQr(); setQr(q);
      // Use the backend's phone-reachable public URL (PUBLIC_BASE_URL / tunnel),
      // not window.location.origin: on this PC that origin is often localhost or
      // the LAN IP, which a phone on mobile data cannot open.
      const url = emergencyQrUrl(q, window.location.origin);
      setImg(await QRCode.toDataURL(url, { width: 240, margin: 1 }));
      setQrErr("");
    } catch (ex: any) {
      setImg("");
      setQrErr(ex.message || "Could not load your emergency QR code. Check that the backend is running, then reload this page.");
    }
    setSessions(await api.emergencySessions().catch(() => []));
    setPreview(await api.emergencyPreview().catch(() => null));
    setPinStatus(await api.emergencyPinStatus().catch(() => null));
    setSnapshotStatus(await api.emergencyPublicSnapshotStatus().catch(() => null));
  }, []);
  useEffect(() => { reload(); }, [reload]);

  async function savePin(e: React.FormEvent) {
    e.preventDefault(); setPinMsg(""); setPinErr(""); setPinBusy(true);
    try {
      const r = await api.emergencyPinSet(pinInput.trim());
      setPinInput(""); setPinMsg(r.note || "Emergency PIN saved."); await reload();
    } catch (ex: any) { setPinErr(ex.message || "Could not save the PIN."); }
    finally { setPinBusy(false); }
  }

  async function removePin() {
    if (!confirm("Remove your emergency PIN? Responders without a LIFEKEY account will no longer be able to open your emergency profile.")) return;
    setPinMsg(""); setPinErr(""); setPinBusy(true);
    try {
      const r = await api.emergencyPinRemove();
      setPinMsg(r.note || "Emergency PIN removed."); setPinInput(""); await reload();
    } catch (ex: any) { setPinErr(ex.message || "Could not remove the PIN."); }
    finally { setPinBusy(false); }
  }

  async function togglePublicSnapshot(enabled: boolean) {
    setSnapshotMsg(""); setSnapshotErr(""); setSnapshotBusy(true);
    try {
      const r = await api.emergencySetPublicSnapshot(enabled);
      setSnapshotMsg(r.note || "Public emergency snapshot setting saved.");
      await reload();
    } catch (ex: any) { setSnapshotErr(ex.message || "Could not update the public emergency snapshot setting."); }
    finally { setSnapshotBusy(false); }
  }

  async function downloadCard() {
    setCardMsg(""); setCardErr("");
    try {
      await downloadWithAuth(api.emergencyCardUrl(), "lifekey-emergency-card.pdf");
      setCardMsg("Emergency card downloaded. Print it and keep it in your wallet or phone case.");
    } catch (ex: any) { setCardErr(ex.message || "Could not download the emergency card."); }
  }

  const fullUrl = qr ? emergencyQrUrl(qr, window.location.origin) : "";
  const localOnly = Boolean(fullUrl) && isLoopbackBaseUrl(fullUrl);

  return (
    <div>
      <PageHeader title="Emergency access" subtitle="Secure QR → time-limited, logged emergency profile. Revocable." />
      <Disclaimer />
      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <h2 className="font-semibold">Your emergency QR</h2>
          <p className="mt-1 text-xs text-slate-500">The QR image contains only a secure identifier URL — never raw medical data, passwords, or personal info. If <strong>public emergency snapshot</strong> is on (below), anyone who scans this QR sees basic emergency info (allergies, current/recent medicines, conditions, blood group, emergency contact) without a PIN; every view is logged. For the fuller restricted profile, a responder <strong>without</strong> a LIFEKEY account sets an <strong>emergency PIN</strong> (below): they need your QR <em>and</em> that PIN. Every access request needs a reason and is logged.</p>
          {img
            ? <img src={img} alt="Emergency access QR code" className="my-3 h-56 w-56 rounded-lg border border-lavender-100 bg-white p-2" />
            : qrErr
              ? <p role="alert" className="my-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{qrErr}</p>
              : <div className="my-3 flex h-56 w-56 items-center justify-center rounded-lg border border-lavender-100 bg-white"><Spinner /></div>}
          {fullUrl && <p className="break-all text-xs text-slate-400">{fullUrl}</p>}
          {localOnly && (
            <p role="alert" className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              <strong>This QR link only works on this computer.</strong> A phone cannot open localhost.
              Open the app through a public tunnel URL, or set <code>PUBLIC_BASE_URL</code> to a phone-reachable address
              (and clear any saved manual QR address under Identity → “Phone cannot open the QR?”).
            </p>
          )}
          <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm">
            <p className="text-xs text-slate-500">Your patient code (printed on your emergency card)</p>
            <p className="text-lg font-semibold tracking-wide">{preview?.patient_code || "…"}</p>
            <p className="mt-1 text-xs text-slate-500">
              If the QR can&apos;t be scanned or your phone is unavailable, a responder can type this code together with your emergency PIN on the emergency page.
            </p>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button onClick={async () => { await api.regenerateQr(); reload(); }}>Regenerate QR</Button>
            <Button variant="danger" onClick={async () => { if (qr && confirm("Revoke this QR? It will stop working.")) { await api.revokeQr(qr.id); reload(); } }}>Revoke QR</Button>
            <Button variant="ghost" onClick={downloadCard}>Download printable emergency card (PDF)</Button>
          </div>
          {cardMsg && <p role="status" className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{cardMsg}</p>}
          {cardErr && <p role="alert" className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{cardErr}</p>}
          <p className="mt-3 text-xs text-slate-500">
            The printed card holds the same restricted emergency information <strong>offline</strong> (no app or internet needed) plus your patient code — keep a copy with you.
            Connectivity fallback: if this device can&apos;t reach LIFEKEY, use your printed emergency info / emergency contact; verify clinically. Expired/invalid tokens are handled safely.
          </p>
        </Card>

        <Card>
          <h2 className="font-semibold">What an authorised responder will see</h2>
          <p className="mt-1 text-xs text-slate-500">Restricted, minimum-necessary profile. A responder must either be signed in as an emergency professional or use your QR + emergency PIN, enter a reason, and every view is logged and expires after a short time. If you enable the public emergency snapshot, a smaller subset of these fields is shown to anyone who scans your QR and is logged too.</p>
          {!preview ? <div className="flex justify-center p-4"><Spinner /></div> : (
            <div className="mt-3 space-y-3 text-sm">
              <p className="rounded-lg bg-slate-50 p-2 text-xs text-slate-600">
                <strong>{preview.name}</strong> · Patient code {preview.patient_code}
                {preview.date_of_birth ? ` · Born ${preview.date_of_birth}` : ""}
              </p>
              <PreviewBlock title="Important warnings" items={preview.important_warnings} empty="None documented" />
              <PreviewBlock title="Blood group" text={preview.blood_group ? `${preview.blood_group} ${preview.blood_group_verified ? "(verified)" : "(unverified)"}` : "Not documented"} />
              <PreviewBlock title="Allergies" items={(preview.allergies || []).map((a: any) => `${a.allergen}${a.reaction ? ` — ${a.reaction}` : ""}${a.severity ? ` (${a.severity})` : ""}`)} empty="Not documented" />
              <PreviewBlock title="Current & recent medicines" items={(preview.current_and_recent_medications || []).map((m: any) => [m.name, m.dosage, m.frequency].filter(Boolean).join(" "))} empty="Not documented" />
              <PreviewBlock title="Conditions" items={(preview.documented_conditions || []).map((c: any) => c.name)} empty="Not documented" />
              <PreviewBlock title="Emergency contacts" items={(preview.emergency_contacts || []).map((c: any) => [c.name, c.phone, c.relation ? `(${c.relation})` : ""].filter(Boolean).join(" "))} empty="Not documented" />
              {preview.unresolved_information && <p className="text-xs text-amber-700">{preview.unresolved_information}</p>}
              <p className="text-xs text-slate-500">{preview.not_documented_note}</p>
            </div>
          )}
        </Card>
      </div>

      <Card className="mt-4">
        <h2 className="font-semibold">Public emergency snapshot — basic info for anyone who scans your QR</h2>
        <p className="mt-1 text-xs text-slate-500">
          If a bystander or responder finds you unconscious and scans your QR, they may not know you or your PIN. When this is <strong>ON</strong>,
          the QR opens a basic emergency snapshot for anyone: your name, blood group, allergies, current &amp; recent medicines, conditions, previous
          surgeries, emergency contact and warnings. It never includes documents, lab results, appointments or your full history. Every view is
          logged in your audit history. The QR image itself still contains no medical data.
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Turn this <strong>OFF</strong> if you want scanning your QR to show nothing until the emergency PIN or a signed-in emergency professional is used.
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          {!snapshotStatus ? <Spinner /> : (
            <>
              <p className="text-sm">
                Status:{" "}
                {snapshotStatus.enabled
                  ? <span className="font-medium text-emerald-700">Public emergency snapshot is ON</span>
                  : <span className="font-medium text-slate-600">Public emergency snapshot is OFF</span>}
              </p>
              <Button type="button" variant={snapshotStatus.enabled ? "danger" : "primary"} disabled={snapshotBusy}
                onClick={() => togglePublicSnapshot(!snapshotStatus.enabled)}>
                {snapshotBusy ? "Saving…" : snapshotStatus.enabled ? "Turn public snapshot OFF" : "Turn public snapshot ON"}
              </Button>
            </>
          )}
        </div>
        {snapshotMsg && <p role="status" className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{snapshotMsg}</p>}
        {snapshotErr && <p role="alert" className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{snapshotErr}</p>}
      </Card>

      <Card className="mt-4">
        <h2 className="font-semibold">Emergency PIN — for responders who don&apos;t have a LIFEKEY account</h2>
        <p className="mt-1 text-xs text-slate-500">
          In an emergency, a bystander, paramedic or a clinician at another hospital may not have a LIFEKEY login.
          If you set a personal emergency PIN, they can open this same restricted emergency profile using <strong>your QR code (or the patient code on your printed card) + this PIN</strong>,
          plus their name and a reason. The PIN is stored only as a secure hash, is never on the QR code or card, and is never shown to anyone.
        </p>
        <ul className="mt-2 list-disc pl-5 text-xs text-slate-500">
          <li>Every attempt is logged in your audit history; 5 wrong PIN tries lock PIN access for 15 minutes.</li>
          <li>When the PIN is used, you are notified and can revoke that session immediately (below).</li>
          <li>You can change or remove the PIN at any time. Without a PIN, only signed-in emergency professionals can open the fuller restricted profile (the public snapshot is controlled separately above).</li>
          <li>Share the PIN only with people you trust, and never post it publicly. Avoid easy PINs like 0000, 1111 or 1234.</li>
        </ul>
        <div className="mt-3">
          {!pinStatus ? <div className="flex justify-center p-2"><Spinner /></div> : (
            <p className="text-sm">
              Status:{" "}
              {pinStatus.enabled
                ? <span className="font-medium text-emerald-700">PIN access is ON</span>
                : <span className="font-medium text-slate-600">PIN access is OFF</span>}
              {pinStatus.enabled && pinStatus.set_at && <span className="text-xs text-slate-400"> · set {new Date(pinStatus.set_at).toLocaleString()}</span>}
              {pinStatus.locked && <span className="block text-xs text-red-600">Temporarily locked after too many wrong attempts{pinStatus.locked_until ? ` until ${new Date(pinStatus.locked_until).toLocaleTimeString()}` : ""}. You can still change the PIN below.</span>}
            </p>
          )}
        </div>
        <form onSubmit={savePin} className="mt-3 flex flex-wrap items-end gap-2">
          <div className="min-w-[200px] flex-1">
            <Field label={pinStatus?.enabled ? "Change emergency PIN (4–8 digits)" : "Set emergency PIN (4–8 digits)"} hint="Numbers only. Do not use 0000, 1111, 1234 or similar.">
              <input className={inputClass} type="password" inputMode="numeric" pattern="\d{4,8}" maxLength={8} autoComplete="new-password"
                value={pinInput} onChange={e => setPinInput(e.target.value.replace(/\D/g, "").slice(0, 8))} placeholder="••••" required />
            </Field>
          </div>
          <Button type="submit" disabled={pinBusy || pinInput.trim().length < 4}>{pinBusy ? "Saving…" : pinStatus?.enabled ? "Change PIN" : "Set PIN"}</Button>
          {pinStatus?.enabled && <Button type="button" variant="danger" onClick={removePin} disabled={pinBusy}>Remove PIN</Button>}
        </form>
        {pinMsg && <p role="status" className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{pinMsg}</p>}
        {pinErr && <p role="alert" className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{pinErr}</p>}
      </Card>

      <Card className="mt-4">
        <h2 className="font-semibold">Emergency access history</h2>
        <ul className="mt-3 space-y-2 text-sm">
          {sessions.map((s: any) => (
            <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-lavender-100 p-2">
              <span>
                {s.professional} · {s.reason}
                <br />
                <span className="text-xs text-slate-400">
                  {s.access_method === "emergency_pin" ? "Emergency PIN (responder without an account)" : "Signed-in professional account"}
                  {" · "}{new Date(s.created_at).toLocaleString()} → expires {new Date(s.expires_at).toLocaleTimeString()}
                </span>
              </span>
              <span className="flex items-center gap-2">
                <span className="text-xs font-medium capitalize">{s.status === "active" ? "Active" : s.status === "revoked" ? "Revoked by you" : s.status === "expired" ? "Expired" : s.status}</span>
                {s.status === "active" && <Button variant="danger" onClick={async () => { await api.emergencyRevoke(s.id); reload(); }}>Revoke</Button>}
              </span>
            </li>
          ))}
          {!sessions.length && <li className="text-slate-500">No emergency access events.</li>}
        </ul>
        <p className="mt-2 text-xs text-slate-500">All emergency access is logged in your audit history. Post-emergency audit preserved.</p>
      </Card>
    </div>
  );
}

function PreviewBlock({ title, items, empty, text }: { title: string; items?: string[]; empty?: string; text?: string }) {
  const list = (items || []).filter(Boolean);
  return (
    <div>
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">{title}</h3>
      {text ? <p className="text-slate-700">{text}</p> : list.length ? (
        <ul className="mt-0.5 list-disc pl-5 text-slate-700">{list.map((x, i) => <li key={i}>{x}</li>)}</ul>
      ) : <p className="text-slate-500">{empty || "Not documented"}</p>}
    </div>
  );
}
