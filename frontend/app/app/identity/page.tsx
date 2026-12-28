"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import QRCode from "qrcode";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, PageHeader, Spinner, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import {
  effectiveQrBase,
  emergencyQrUrl,
  getQrBaseOverride,
  isLoopbackBaseUrl,
  normalizeBaseUrl,
  saveQrBaseOverride,
} from "@/lib/qr";

export default function IdentityPage() { return <RequireAuth roles={["patient"]}><AppShell><Identity /></AppShell></RequireAuth>; }

function Identity() {
  const [id, setId] = useState<any>(null);
  const [qrImg, setQrImg] = useState("");
  const [err, setErr] = useState("");
  const [copied, setCopied] = useState("");
  const [origin, setOrigin] = useState("");
  const [baseOverride, setBaseOverride] = useState("");
  const [baseInput, setBaseInput] = useState("");
  const [baseMsg, setBaseMsg] = useState("");
  const [baseErr, setBaseErr] = useState("");

  useEffect(() => {
    let alive = true;
    const winOrigin = window.location.origin;
    const saved = getQrBaseOverride();
    setOrigin(winOrigin);
    setBaseOverride(saved);
    (async () => {
      try {
        const data = await api.myIdentity();
        if (!alive) return;
        setId(data);
        const auto = data?.emergency_qr ? effectiveQrBase(data.emergency_qr, winOrigin, "") : "";
        setBaseInput(saved || auto);
      } catch (ex: any) {
        if (alive) setErr(ex.message || "Could not load your identity.");
      }
    })();
    return () => { alive = false; };
  }, []);

  const qr = id?.emergency_qr;
  const fullUrl = qr && origin ? emergencyQrUrl(qr, origin, baseOverride) : "";
  const localOnly = Boolean(fullUrl) && isLoopbackBaseUrl(fullUrl);

  useEffect(() => {
    if (!qr || !origin) { setQrImg(""); return; }
    let alive = true;
    const url = emergencyQrUrl(qr, origin, baseOverride);
    QRCode.toDataURL(url, { width: 280, margin: 2 })
      .then(img => { if (alive) setQrImg(img); })
      .catch(() => { if (alive) setQrImg(""); });
    return () => { alive = false; };
  }, [qr, origin, baseOverride]);

  async function copy(text: string, label: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(label); setTimeout(() => setCopied(""), 1500);
    } catch { setErr("Copy failed — select the text and copy it manually."); }
  }

  function applyBase(e: React.FormEvent) {
    e.preventDefault();
    setBaseErr(""); setBaseMsg("");
    const normalized = normalizeBaseUrl(baseInput);
    if (!normalized) {
      setBaseErr("Enter a full address such as http://192.168.1.20:3000 or https://your-tunnel.example");
      return;
    }
    saveQrBaseOverride(normalized);
    setBaseOverride(normalized);
    setBaseInput(normalized);
    setBaseMsg("QR address saved for this browser.");
  }

  function resetBase() {
    saveQrBaseOverride("");
    setBaseOverride("");
    const auto = qr && origin ? effectiveQrBase(qr, origin, "") : "";
    setBaseInput(auto);
    setBaseMsg("Using the automatically detected address.");
    setBaseErr("");
  }

  return (
    <div>
      <PageHeader title="Medical identity" subtitle="Unique LIFEKEY identity and emergency QR." />
      {err && <p role="alert" className="mb-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="font-semibold">Emergency QR code</h2>
          <p className="text-xs text-slate-500">
            Scan this with a phone camera to open the emergency page. The QR contains only a secure identifier link — never medical data.
            If you leave the patient-controlled <strong>public emergency snapshot</strong> on (see Emergency access), anyone who scans it sees basic
            emergency info (allergies, medicines, conditions, blood group, contact) and every view is logged. The fuller restricted profile still
            needs your emergency PIN (or a signed-in emergency professional account) and a reason; every access request is logged and notifies you.
          </p>
          <div className="flex flex-col items-start gap-3 sm:flex-row sm:items-center">
            {qrImg ? (
              <img src={qrImg} alt="Your emergency QR code" className="h-56 w-56 rounded-lg border border-lavender-100 bg-white p-2" />
            ) : !err ? (
              <div className="flex h-56 w-56 items-center justify-center rounded-lg border border-lavender-100 bg-white"><Spinner /></div>
            ) : null}
            <div className="min-w-0 space-y-2 text-sm">
              <div>
                <p className="text-xs text-slate-500">Patient code</p>
                <p className="font-mono font-semibold">{id?.patient_code || "…"}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Identity code</p>
                <p className="break-all font-mono text-xs">{id?.identity_code || "…"}</p>
              </div>
              {qrImg && (
                <a href={qrImg} download="lifekey-emergency-qr.png" className="inline-block text-sm text-lavender-600 underline">
                  Download QR image (PNG)
                </a>
              )}
            </div>
          </div>
          {fullUrl && (
            <div className={`rounded-lg p-2 ${localOnly ? "bg-amber-50" : "bg-slate-50"}`}>
              <p className="text-xs text-slate-500">Emergency link (encoded in the QR)</p>
              <p className="break-all font-mono text-xs text-slate-600">{fullUrl}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <Button variant="ghost" onClick={() => copy(fullUrl, "link")}>{copied === "link" ? "Link copied" : "Copy link"}</Button>
                <Button variant="ghost" onClick={() => copy(id?.patient_code || "", "code")}>{copied === "code" ? "Code copied" : "Copy patient code"}</Button>
              </div>
              {localOnly ? (
                <p role="alert" className="mt-2 text-xs text-amber-900">
                  <strong>This address only works on this computer.</strong> A phone cannot open localhost.
                  Use this PC&apos;s LAN address (http://192.168.x.x:3000) on the same Wi-Fi, or a tunnel/public URL —
                  change it under “Phone cannot open the QR?” below.
                </p>
              ) : (
                <p className="mt-2 text-xs text-slate-500">
                  Phones must be able to reach this address. Same Wi-Fi: allow inbound TCP 3000 in Windows Firewall if the scan cannot connect
                  (run <code>scripts/allow-lan-firewall.ps1</code> as Administrator). Other networks: use a tunnel/public URL.
                </p>
              )}
            </div>
          )}
          {qr && (
            <details className="rounded-lg border border-lavender-100 p-2 text-xs text-slate-600">
              <summary className="cursor-pointer text-lavender-600 underline">Phone cannot open the QR? Change the link address</summary>
              <form onSubmit={applyBase} className="mt-2 space-y-2">
                <p>
                  Address encoded in the QR and emergency link. On the same Wi-Fi this is detected automatically from this PC&apos;s LAN IP;
                  for another network paste a tunnel/public URL (Cloudflare Tunnel, ngrok, ...) or set <code>PUBLIC_BASE_URL</code> in the backend <code>.env</code>.
                </p>
                <div className="flex flex-wrap gap-2">
                  <input
                    className={`${inputClass} min-w-0 flex-1`}
                    value={baseInput}
                    onChange={e => setBaseInput(e.target.value)}
                    placeholder="http://192.168.1.20:3000 or https://your-tunnel.example"
                    aria-label="QR base URL"
                  />
                  <Button type="submit" variant="ghost">Save address</Button>
                  {baseOverride && <Button type="button" variant="ghost" onClick={resetBase}>Use automatic</Button>}
                </div>
                {baseErr && <p role="alert" className="text-red-700">{baseErr}</p>}
                {baseMsg && <p role="status" className="text-emerald-700">{baseMsg}</p>}
                <p>Keep both LIFEKEY servers running, and keep any tunnel running while the QR is in use.</p>
              </form>
            </details>
          )}
          <p className="text-xs text-slate-500">
            Manage the QR (regenerate or revoke it), set your <strong>emergency PIN</strong> for responders who have no account,
            download a printable <strong>emergency card</strong>, and see who accessed your record on the{" "}
            <Link href="/app/emergency" className="text-lavender-600 underline">Emergency</Link> page.
          </p>
        </Card>

        <Card className="space-y-2 text-sm">
          <h2 className="font-semibold">Identity details</h2>
          <Row k="Patient code" v={id?.patient_code} />
          <Row k="Identity code" v={id?.identity_code} />
          <Row k="Emergency QR" v={id ? (id.emergency_qr ? "Active" : "Not created yet") : "…"} />
          <p className="pt-2 text-xs text-slate-500">
            A secure, unique identity. The QR contains only a secure identifier, never raw medical data.
            Expired, revoked or invalid links are rejected.
          </p>
        </Card>
      </div>
    </div>
  );
}

function Row({ k, v }: { k: string; v: any }) {
  return (
    <div className="flex justify-between gap-3 border-b border-lavender-50 py-1">
      <span className="text-slate-500">{k}</span>
      <span className="break-all text-right font-mono">{v || "—"}</span>
    </div>
  );
}
