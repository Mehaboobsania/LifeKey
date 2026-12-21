"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth, homeForRole } from "@/lib/auth";
import { Button, Card, Field, inputClass } from "@/components/ui";

const DEMOS = [
  ["Patient", "patient@lifekey.demo"],
  ["Doctor", "doctor@lifekey.demo"],
  ["Family", "family@lifekey.demo"],
  ["Caregiver", "caregiver@lifekey.demo"],
  ["Emergency", "emergency@lifekey.demo"],
  ["Admin", "admin@lifekey.demo"],
];

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("patient@lifekey.demo");
  const [password, setPassword] = useState("LifekeyDemo123!");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  function safeNext(): string | null {
    if (typeof window === "undefined") return null;
    const n = new URLSearchParams(window.location.search).get("next");
    if (!n || !n.startsWith("/") || n.startsWith("//") || n.startsWith("/login")) return null;
    return n;
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setBusy(true);
    try { const u = await login(email, password); router.push(safeNext() || homeForRole(u.role)); }
    catch (ex: any) { setErr(ex.message || "Login failed"); }
    finally { setBusy(false); }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-16">
      <div className="mb-6 text-center"><Link href="/" className="text-2xl font-semibold text-lavender-600">🔑 LIFEKEY</Link></div>
      <Card>
        <h1 className="mb-4 text-xl font-semibold">Log in</h1>
        <form onSubmit={onSubmit} className="space-y-4">
          <Field label="Email"><input className={inputClass} type="email" value={email} onChange={e => setEmail(e.target.value)} required autoComplete="username" /></Field>
          <Field label="Password"><input className={inputClass} type="password" value={password} onChange={e => setPassword(e.target.value)} required autoComplete="current-password" /></Field>
          {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
          <Button type="submit" className="w-full" disabled={busy}>{busy ? "Logging in…" : "Log in"}</Button>
        </form>
        <p className="mt-4 text-sm text-slate-500">No account? <Link href="/register" className="text-lavender-600 underline">Register</Link></p>
        <p className="mt-1 text-sm text-slate-500"><Link href="/forgot-password" className="text-lavender-600 underline">Forgot your password?</Link></p>
      </Card>

      <Card className="mt-4">
        <h2 className="mb-2 text-sm font-semibold text-slate-700">Demo accounts (synthetic data)</h2>
        <p className="mb-2 text-xs text-slate-500">Password for all: <code>LifekeyDemo123!</code> (available when backend seeds development data)</p>
        <div className="flex flex-wrap gap-2">
          {DEMOS.map(([label, em]) => <button key={em} type="button" onClick={() => { setEmail(em); setPassword("LifekeyDemo123!"); }} className="rounded-lg border border-lavender-200 px-2.5 py-1 text-xs text-lavender-600 hover:bg-lavender-50">{label}</button>)}
        </div>
      </Card>
    </main>
  );
}
