"use client";
import { useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Button, Card, Field, inputClass } from "@/components/ui";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [result, setResult] = useState<any>(null);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setBusy(true); setResult(null);
    try { setResult(await api.forgotPassword(email)); }
    catch (ex: any) { setErr(ex.message || "Request failed"); }
    finally { setBusy(false); }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-16">
      <div className="mb-6 text-center"><Link href="/" className="text-2xl font-semibold text-lavender-600">🔑 LIFEKEY</Link></div>
      <Card>
        <h1 className="mb-2 text-xl font-semibold">Reset your password</h1>
        <p className="mb-4 text-sm text-slate-500">Enter your account email. If an account exists, a reset link is sent. The response is identical either way (no account enumeration).</p>
        <form onSubmit={onSubmit} className="space-y-4">
          <Field label="Email"><input className={inputClass} type="email" value={email} onChange={e => setEmail(e.target.value)} required autoComplete="email" /></Field>
          {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
          <Button type="submit" className="w-full" disabled={busy}>{busy ? "Sending…" : "Send reset link"}</Button>
        </form>
        {result && (
          <div className="mt-4 rounded-lg bg-teal-50 p-3 text-sm text-teal-800">
            <p>{result.status}</p>
            <p className="mt-1 text-xs">Delivery: {result.delivery === "smtp" ? "email sent via SMTP" : "local outbox (not emailed — configure SMTP for real delivery)"}.</p>
            {result.reset_url && (
              <p className="mt-2 text-xs">Local demo link: <Link href={result.reset_url} className="underline">{result.reset_url}</Link></p>
            )}
          </div>
        )}
        <p className="mt-4 text-sm text-slate-500">Remembered it? <Link href="/login" className="text-lavender-600 underline">Back to log in</Link></p>
      </Card>
    </main>
  );
}
