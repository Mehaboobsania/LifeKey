"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { Button, Card, Field, inputClass } from "@/components/ui";

const ROLES = ["patient", "doctor", "family_member", "caregiver", "emergency_medical", "administrator"];

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({ email: "", password: "", full_name: "", role: "patient", first_name: "", last_name: "", date_of_birth: "", preferred_language: "en" });
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const [agree, setAgree] = useState(false);
  const set = (k: string, v: string) => setForm(f => ({ ...f, [k]: v }));

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      if (!agree) { setErr("Please accept the Terms + Privacy Policy."); return; }
      await register({ ...form, agree_terms: agree, date_of_birth: form.date_of_birth || undefined });
      router.push("/login");
    } catch (ex: any) { setErr(ex.message || "Registration failed"); }
    finally { setBusy(false); }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-16">
      <div className="mb-6 text-center"><Link href="/" className="text-2xl font-semibold text-lavender-600">🔑 LIFEKEY</Link></div>
      <Card>
        <h1 className="mb-4 text-xl font-semibold">Create your account</h1>
        <form onSubmit={onSubmit} className="space-y-4">
          <Field label="Role">
            <select className={inputClass} value={form.role} onChange={e => set("role", e.target.value)}>
              {ROLES.map(r => <option key={r} value={r}>{r.replace(/_/g, " ")}</option>)}
            </select>
          </Field>
          <Field label="Full name"><input className={inputClass} value={form.full_name} onChange={e => set("full_name", e.target.value)} required /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="First name"><input className={inputClass} value={form.first_name} onChange={e => set("first_name", e.target.value)} /></Field>
            <Field label="Last name"><input className={inputClass} value={form.last_name} onChange={e => set("last_name", e.target.value)} /></Field>
          </div>
          <Field label="Email"><input className={inputClass} type="email" value={form.email} onChange={e => set("email", e.target.value)} required autoComplete="username" /></Field>
          <Field label="Password" hint="At least 8 characters."><input className={inputClass} type="password" value={form.password} onChange={e => set("password", e.target.value)} required minLength={8} autoComplete="new-password" /></Field>
          <Field label="Date of birth (optional)"><input className={inputClass} type="date" value={form.date_of_birth} onChange={e => set("date_of_birth", e.target.value)} /></Field>
          <label className="flex items-start gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={agree} onChange={e => setAgree(e.target.checked)} className="mt-0.5" />
            <span>I accept the <a href="/legal/terms" className="underline" target="_blank" rel="noreferrer">Terms</a> + <a href="/legal/privacy" className="underline" target="_blank" rel="noreferrer">Privacy Policy</a>, and confirm I will not upload real patient data without authorisation.</span>
          </label>
          {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
          <Button type="submit" className="w-full" disabled={busy}>{busy ? "Creating…" : "Create account"}</Button>
        </form>
        <p className="mt-4 text-sm text-slate-500">Already have an account? <Link href="/login" className="text-lavender-600 underline">Log in</Link></p>
      </Card>
    </main>
  );
}

