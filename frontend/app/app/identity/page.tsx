"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import QRCode from "qrcode";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";

export default function IdentityPage() { return <RequireAuth roles={["patient"]}><AppShell><Identity /></AppShell></RequireAuth>; }

function Identity() {
  const [id, setId] = useState<any>(null);
  const [qrImg, setQrImg] = useState("");
  const [err, setErr] = useState("");
  const [copied, setCopied] = useState("");

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const data = await api.myIdentity();
        if (!alive) return;
        setId(data);
        if (data?.emergency_qr?.access_url) {
          const url = window.location.origin + data.emergency_qr.access_url;
          const img = await QRCode.toDataURL(url, { width: 280, margin: 2 });
          if (alive) setQrImg(img);
        }
      } catch (ex: any) {
        if (alive) setErr(ex.message || "Could not load your identity.");
      }
    })();
    return () => { alive = false; };
  }, []);

  async function copy(text: string, label: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(label); setTimeout(() => setCopied(""), 1500);
    } catch { setErr("Copy failed — select the text and copy it manually."); }
  }

  const fullUrl = id?.emergency_qr?.access_url
    ? (typeof window !== "undefined" ? window.location.origin : "") + id.emergency_qr.access_url
    : "";

  return (
    <div>
      <PageHeader title="Medical identity" subtitle="Unique LIFEKEY identity and emergency QR." />
      {err && <p role="alert" className="mb-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="font-semibold">Emergency QR code</h2>
          <p className="text-xs text-slate-500">
            Scan this with a phone camera to open the emergency page. The QR contains only a secure identifier link — never medical data.
            A responder still needs your emergency PIN (or a signed-in emergency professional account) and a reason before seeing anything;
            every access request is logged and notifies you.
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
            <div className="rounded-lg bg-slate-50 p-2">
              <p className="text-xs text-slate-500">Emergency link</p>
              <p className="break-all font-mono text-xs text-slate-600">{fullUrl}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <Button variant="ghost" onClick={() => copy(fullUrl, "link")}>{copied === "link" ? "Link copied" : "Copy link"}</Button>
                <Button variant="ghost" onClick={() => copy(id?.patient_code || "", "code")}>{copied === "code" ? "Code copied" : "Copy patient code"}</Button>
              </div>
            </div>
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
