"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Button, Card, Field, inputClass } from "@/components/ui";

export default function ResetPasswordPage() {
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [done, setDone] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const t = new URLSearchParams(window.location.search).get("token");
    if (t) setToken(t);
  }, []);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    if (password.length < 8) { setErr("Password must be at least 8 characters."); return; }
    if (password !== confirm) { setErr("Passwords do not match."); return; }
    setBusy(true);
    try { await api.resetPassword(token.trim(), password); setDone(true); }
    catch (ex: any) { setErr(ex.message || "Reset failed"); }
    finally { setBusy(false); }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-16">
      <div className="mb-6 text-center"><Link href="/" className="text-2xl font-semibold text-lavender-600">🔑 LIFEKEY</Link></div>
      <Card>
        <h1 className="mb-2 text-xl font-semibold">Choose a new password</h1>
        {done ? (
          <div className="rounded-lg bg-teal-50 p-3 text-sm text-teal-800">
            Password updated. All existing sessions were revoked. <Link href="/login" className="underline">Log in</Link>.
          </div>
        ) : (
          <form onSubmit={onSubmit} className="space-y-4">
            <Field label="Reset token"><input className={inputClass} value={token} onChange={e => setToken(e.target.value)} required autoComplete="off" /></Field>
            <Field label="New password"><input className={inputClass} type="password" value={password} onChange={e => setPassword(e.target.value)} required autoComplete="new-password" /></Field>
            <Field label="Confirm new password"><input className={inputClass} type="password" value={confirm} onChange={e => setConfirm(e.target.value)} required autoComplete="new-password" /></Field>
            {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
            <Button type="submit" className="w-full" disabled={busy}>{busy ? "Updating…" : "Update password"}</Button>
          </form>
        )}
        <p className="mt-4 text-sm text-slate-500">Need a new link? <Link href="/forgot-password" className="text-lavender-600 underline">Request another</Link></p>
      </Card>
    </main>
  );
}
