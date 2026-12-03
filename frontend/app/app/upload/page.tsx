"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Disclaimer, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

const SOURCES = [
  ["uploaded", "Smart scan / upload"], ["email", "Email-to-LIFEKEY"], ["hospital_portal", "Hospital portal import"],
  ["lab", "Diagnostic laboratory"], ["abdm", "ABDM / ABHA"], ["patient", "Patient reported"],
];

export default function UploadPage() {
  return <RequireAuth roles={["patient"]}><AppShell><Upload /></AppShell></RequireAuth>;
}

function Upload() {
  const [file, setFile] = useState<File | null>(null);
  const [source, setSource] = useState("uploaded");
  const [title, setTitle] = useState("");
  const [msg, setMsg] = useState<any>(null); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const [integrations, setIntegrations] = useState<any>(null);

  useEffect(() => { api.integrationStatus().then(setIntegrations).catch(() => {}); }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setMsg(null);
    if (!file) { setErr("Choose a PDF, JPG, JPEG or PNG."); return; }
    if (file.size > 25 * 1024 * 1024) { setErr("File too large (max 25 MB)."); return; }
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("source", source);
      form.append("title", title);
      // route to right endpoint
      let res;
      if (source === "email") res = await api.importEmail(form);
      else if (source === "hospital_portal") res = await api.importHospitalPortal(form);
      else res = await api.uploadDocument(form);
      setMsg(res);
    } catch (ex: any) { setErr(ex.message || "Upload failed"); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <PageHeader title="Smart scan & upload" subtitle="Upload PDFs or images; OCR + structured extraction; you confirm before anything is verified." />
      <Disclaimer />
      <Card className="mt-5 max-w-2xl">
        <form onSubmit={submit} className="space-y-4">
          <Field label="Document type">
            <select className={inputClass} value={source} onChange={e => setSource(e.target.value)}>{SOURCES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          </Field>
          <Field label="Title (optional)"><input className={inputClass} value={title} onChange={e => setTitle(e.target.value)} /></Field>
          <Field label="File (PDF, JPG, JPEG, PNG — max 25 MB)" hint="On a phone you can capture a photo of a document; your browser may offer camera capture.">
            <input className={inputClass} type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" capture="environment"
              onChange={e => setFile(e.target.files?.[0] || null)} />
          </Field>
          {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
          <Button type="submit" disabled={busy}>{busy ? "Processing…" : "Upload & process"}</Button>
        </form>
        {msg && <pre className="mt-4 max-h-60 overflow-auto rounded-lg bg-slate-50 p-3 text-xs">{JSON.stringify(msg, null, 2)}</pre>}
      </Card>

      <Card className="mt-5 max-w-2xl">
        <h2 className="font-semibold">Integration status (honest)</h2>
        <pre className="mt-2 max-h-60 overflow-auto rounded-lg bg-slate-50 p-3 text-xs">{JSON.stringify(integrations, null, 2)}</pre>
        <p className="mt-2 text-xs text-slate-500">ABDM uses a clearly-labelled sandbox mock unless real sandbox credentials are configured. Lab uses synthetic demo data. No Gmail/portal access. No portal scraping.</p>
      </Card>
    </div>
  );
}
