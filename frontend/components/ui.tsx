import React from "react";

export function Button({ children, variant = "primary", className = "", ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "ghost" }) {
  const styles = {
    primary: "bg-lavender-500 text-white hover:bg-lavender-600",
    secondary: "bg-white text-lavender-600 border border-lavender-200 hover:bg-lavender-50",
    danger: "bg-red-600 text-white hover:bg-red-700",
    ghost: "bg-transparent text-lavender-600 hover:bg-lavender-100",
  }[variant];
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition disabled:opacity-50 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-lavender-400 ${styles} ${className}`}
    >
      {children}
    </button>
  );
}

export function Card({ children, className = "", ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div {...props} className={`rounded-xl border border-lavender-100 bg-white p-5 shadow-sm ${className}`}>{children}</div>;
}

export function Badge({ children, tone = "default" }: { children: React.ReactNode; tone?: "default" | "success" | "warn" | "danger" | "info" }) {
  const t = {
    default: "bg-lavender-100 text-lavender-600",
    success: "bg-teal-100 text-teal-600",
    warn: "bg-amber-100 text-amber-700",
    danger: "bg-red-100 text-red-700",
    info: "bg-sky-100 text-sky-700",
  }[tone];
  return <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${t}`}>{children}</span>;
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-slate-700">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

export const inputClass = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-lavender-400 focus:outline-none focus:ring-2 focus:ring-lavender-200";

export function Spinner() { return <div className="h-6 w-6 animate-spin rounded-full border-2 border-lavender-200 border-t-lavender-500" aria-label="Loading" />; }

export function EmptyState({ title, body }: { title: string; body?: string }) {
  return <Card className="text-center"><p className="font-medium text-slate-700">{title}</p>{body && <p className="mt-1 text-sm text-slate-500">{body}</p>}</Card>;
}

export function Disclaimer({ children }: { children?: React.ReactNode }) {
  return (
    <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800" role="note">
      {children ?? "LIFEKEY shows information from your own records only. It is not medical advice, diagnosis, or a substitute for a qualified clinician. 'Not documented' is not the same as 'does not exist'."}
    </p>
  );
}

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: React.ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div><h1 className="text-2xl font-semibold text-slate-800">{title}</h1>{subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}</div>
      {action}
    </div>
  );
}

export function verificationTone(v: string): "success" | "warn" | "danger" | "info" | "default" {
  if (["provider_verified", "verified", "confirmed", "doctor_added", "imported_from_authorised_provider"].includes(v)) return "success";
  if (["requires_review", "patient_reported", "extracted_from_document", "caregiver_reported", "conflict_detected"].includes(v)) return "warn";
  if (["rejected", "corrected"].includes(v)) return "danger";
  return "default";
}
