"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { useI18n, LanguageSwitcher } from "@/lib/i18n";
import { A11yControls } from "@/lib/a11y";

const PATIENT_NAV = [
  ["dashboard", "/app"], ["profile", "/app/profile"], ["identity", "/app/identity"],
  ["timeline", "/app/timeline"], ["memory", "/app/memory"], ["documents", "/app/documents"], ["smartScan", "/app/upload"],
  ["askAI", "/app/chat"], ["consultation", "/app/consult"], ["emergency", "/app/emergency"],
  ["sharing", "/app/sharing"], ["family", "/app/family"], ["conflicts", "/app/conflicts"],
  ["completeness", "/app/completeness"], ["briefs", "/app/briefs"], ["notifications", "/app/notifications"],
  ["audit", "/app/audit"], ["export", "/app/export"], ["settings", "/app/settings"],
];
const DOCTOR_NAV = [["Home", "/doctor"], ["Patients", "/doctor/patients"], ["Add Note", "/doctor/notes"], ["Prescriptions", "/doctor/prescriptions"], ["Share", "/doctor/share"]];
const FAMILY_NAV = [["Patients", "/family"]];
const CAREGIVER_NAV = [["Patients", "/caregiver"]];
const ADMIN_NAV = [["Home", "/admin"], ["Users", "/admin/users"], ["Security", "/admin/security"]];

function navFor(role: string) {
  switch (role) {
    case "doctor": return DOCTOR_NAV;
    case "family_member": return FAMILY_NAV;
    case "caregiver": return CAREGIVER_NAV;
    case "administrator": return ADMIN_NAV;
    default: return PATIENT_NAV;
  }
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const pathname = usePathname();
  const router = useRouter();
  const nav = navFor(user?.role || "patient");

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-20 border-b border-lavender-100 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
          <Link href="/app" className="flex items-center gap-2 font-semibold text-lavender-600">
            <span aria-hidden className="text-xl">🔑</span> LIFEKEY
          </Link>
          <div className="flex items-center gap-3 text-sm">
            <LanguageSwitcher />
            <details className="text-xs"><summary className="cursor-pointer text-slate-500">Accessibility</summary><div className="absolute right-4 mt-1 rounded-lg border border-lavender-200 bg-white p-2"><A11yControls /></div></details>
            {user && <span className="hidden text-slate-500 sm:inline">{user.full_name} · {user.role.replace(/_/g, " ")}</span>}
            <button onClick={() => { logout(); router.push("/login"); }} className="rounded-lg border border-lavender-200 px-3 py-1.5 text-lavender-600 hover:bg-lavender-50">{t("logout")}</button>
          </div>
        </div>
      </header>
      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-6">
        <nav aria-label="Primary" className="hidden w-56 shrink-0 md:block">
          <ul className="space-y-1">
            {nav.map(([label, href]) => (
              <li key={href}>
                <Link href={href} className={`block rounded-lg px-3 py-2 text-sm ${pathname === href ? "bg-lavender-100 font-medium text-lavender-600" : "text-slate-600 hover:bg-lavender-50"}`}>{t(label)}</Link>
              </li>
            ))}
          </ul>
        </nav>
        <main className="min-w-0 flex-1">
          {children}
          <footer className="mt-8 border-t border-lavender-100 pt-4 text-xs text-slate-500">
            LIFEKEY is a personal medical memory — <strong>not an ABDM/ABHA portal</strong>.{" "}
            <Link href="/why-lifekey" className="text-lavender-600 underline">See how LIFEKEY is different →</Link>
          </footer>
        </main>
      </div>
      <nav aria-label="Mobile" className="sticky bottom-0 flex gap-1 overflow-x-auto border-t border-lavender-100 bg-white p-2 md:hidden">
        {nav.slice(0, 8).map(([label, href]) => (
          <Link key={href} href={href} className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-xs ${pathname === href ? "bg-lavender-100 text-lavender-600" : "text-slate-600"}`}>{label}</Link>
        ))}
      </nav>
    </div>
  );
}






