"use client";
import { useCallback, useEffect, useState } from "react";
import QRCode from "qrcode";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Disclaimer, PageHeader } from "@/components/ui";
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
          <h2 className="font-semibold">Emergency profile preview</h2>
          <p className="mt-1 text-xs text-slate-500">What an authorised responder can see (restricted, minimum-necessary).</p>
          <pre className="mt-2 max-h-72 overflow-auto rounded-lg bg-slate-50 p-2 text-xs">{JSON.stringify(preview, null, 2)}</pre>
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
