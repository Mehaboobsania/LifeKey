"use client";
import { useCallback, useEffect, useState } from "react";
import QRCode from "qrcode";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Disclaimer, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";

export default function PatientEmergencyPage() {
  return <RequireAuth roles={["patient"]}><AppShell><PatientEmergency /></AppShell></RequireAuth>;
}

function PatientEmergency() {
  const [qr, setQr] = useState<any>(null); const [img, setImg] = useState("");
  const [sessions, setSessions] = useState<any[]>([]); const [preview, setPreview] = useState<any>(null);

  const reload = useCallback(async () => {
    const q = await api.myQr(); setQr(q);
    const url = window.location.origin + q.access_url;
    setImg(await QRCode.toDataURL(url, { width: 240, margin: 1 }));
    setSessions(await api.emergencySessions().catch(() => []));
    setPreview(await api.emergencyPreview().catch(() => null));
  }, []);
  useEffect(() => { reload(); }, [reload]);

  const fullUrl = qr ? window.location.origin + qr.access_url : "";

  return (
    <div>
      <PageHeader title="Emergency access" subtitle="Secure QR → time-limited, logged emergency profile. Revocable." />
      <Disclaimer />
      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <h2 className="font-semibold">Your emergency QR</h2>
          <p className="mt-1 text-xs text-slate-500">Contains only a secure identifier URL — never raw medical data, passwords, or personal info. Scan requires an authenticated emergency professional + a logged reason. A QR scan does not prove anyone is a doctor.</p>
          {img && <img src={img} alt="Emergency access QR code" className="my-3 h-56 w-56" />}
          <p className="break-all text-xs text-slate-400">{fullUrl}</p>
          <div className="mt-3 flex gap-2">
            <Button onClick={async () => { await api.regenerateQr(); reload(); }}>Regenerate QR</Button>
            <Button variant="danger" onClick={async () => { if (qr && confirm("Revoke this QR? It will stop working.")) { await api.revokeQr(qr.id); reload(); } }}>Revoke QR</Button>
          </div>
          <p className="mt-3 text-xs text-slate-500">Connectivity fallback: if this device can't reach LIFEKEY, use your printed emergency info / emergency contact; verify clinically. Expired/invalid tokens are handled safely.</p>
        </Card>

        <Card>
          <h2 className="font-semibold">What an authorised responder will see</h2>
          <p className="mt-1 text-xs text-slate-500">Restricted, minimum-necessary profile. A responder must be signed in as an emergency professional, enter a reason, and every view is logged and expires after a short time.</p>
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
        <h2 className="font-semibold">Emergency access history</h2>
        <ul className="mt-3 space-y-2 text-sm">
          {sessions.map((s: any) => (
            <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-lavender-100 p-2">
              <span>{s.professional} · {s.reason}<br /><span className="text-xs text-slate-400">{s.created_at} → {s.expires_at}</span></span>
              <span className="flex items-center gap-2"><span className="text-xs">{s.status}</span>{s.status === "active" && <Button variant="danger" onClick={async () => { await api.emergencyRevoke(s.id); reload(); }}>Revoke</Button>}</span>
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
