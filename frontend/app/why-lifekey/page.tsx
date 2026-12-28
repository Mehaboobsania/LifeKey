import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Why LIFEKEY is different from ABDM/ABHA portals",
  description: "LIFEKEY is a patient-owned personal medical memory, not an ABDM/ABHA portal or health ID registry.",
};

const COMPARISON: Array<{ label: string; abdm: string; lifekey: string }> = [
  {
    label: "What it is",
    abdm: "India's government-led national digital health infrastructure: ABHA health IDs, registries for facilities and professionals, consent management and interoperable record exchange.",
    lifekey: "A patient-owned personal medical-memory and action layer for one person or family. It is an independent educational/demo application, not a registry or government portal.",
  },
  {
    label: "How records get in",
    abdm: "Through ABDM-registered healthcare providers and facilities sharing records via consent-based exchange.",
    lifekey: "The patient uploads PDFs, photos or typed entries — from any hospital, lab, pharmacy or paper prescription, whether or not that provider is digitally connected.",
  },
  {
    label: "Identity",
    abdm: "ABHA number / ABHA address issued under ABDM.",
    lifekey: "A LIFEKEY patient code and secure emergency QR that belong to the patient's LIFEKEY account. No ABHA number is needed.",
  },
  {
    label: "What it helps you do",
    abdm: "Link, discover and exchange health records across participating providers in the national ecosystem.",
    lifekey: "Build a verified personal timeline; resolve conflicting facts; ask cited questions; prepare for appointments; communicate across languages; share selectively with family/caregivers; and get emergency help.",
  },
  {
    label: "Who owns the experience",
    abdm: "A national ecosystem designed around interoperability between providers, payers and other covered entities.",
    lifekey: "The patient. The record starts with them, stays portable and is shared only through patient-controlled permissions.",
  },
  {
    label: "How they relate",
    abdm: "The national digital health ecosystem, operated by the National Health Authority (NHA).",
    lifekey: "A complement, not a replacement. LIFEKEY works without ABDM. An optional FHIR export and a clearly-labelled demo ABDM adapter are bridge points for future integration.",
  },
];

const PILLARS: Array<{ icon: string; title: string; body: string }> = [
  {
    icon: "📄",
    title: "Records you already have",
    body: "No ABHA ID, hospital login or facility registration is required. Photograph a paper prescription or upload a PDF from a local lab. LIFEKEY extracts candidate facts and asks you to review them before they become memory.",
  },
  {
    icon: "🧾",
    title: "Memory with provenance",
    body: "Every fact carries its origin: which document, which date, what was extracted and whether a human confirmed it. The integrity engine surfaces duplicates and conflicts instead of silently overwriting earlier records.",
  },
  {
    icon: "🧠",
    title: "Understanding, not just storage",
    body: "Ask questions grounded in your own documented records, with citations. Build an appointment-prep brief from verified facts and your own questions. Use the consultation assistant for multilingual conversations. No diagnosis or prescribing.",
  },
  {
    icon: "🤝",
    title: "Sharing built for everyday care",
    body: "Share specific information with a doctor, family member or caregiver, with an expiry and a revocable permission. The patient sees an audit trail and consent receipts. Doctors get a concise context brief rather than a raw document dump.",
  },
  {
    icon: "🚑",
    title: "An emergency layer for bystanders",
    body: "A QR scan can show a patient-controlled basic snapshot (allergies, medicines, conditions, emergency contact) without a PIN. A PIN or signed-in professional with a reason unlocks the fuller profile. A printable offline card covers no-internet situations. Views are logged and the patient can turn the snapshot off.",
  },
  {
    icon: "📦",
    title: "Portable by design",
    body: "Export JSON, CSV, a PDF summary or an FHIR-compatible bundle. The local setup can run the core memory with SQLite and offline OCR/translation engines. ABDM integration is optional, not the foundation.",
  },
];

export default function WhyLifekeyPage() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <header className="border-b border-lavender-100 bg-white/85 backdrop-blur">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <Link href="/" className="flex items-center gap-2 font-semibold text-lavender-600">
            <span aria-hidden className="text-xl">🔑</span> LIFEKEY
          </Link>
          <nav aria-label="Main" className="flex flex-wrap items-center gap-2 text-sm">
            <Link href="/" className="rounded-lg px-3 py-1.5 text-slate-600 hover:bg-lavender-50 hover:text-lavender-600">Home</Link>
            <Link href="/emergency" className="rounded-lg px-3 py-1.5 text-slate-600 hover:bg-lavender-50 hover:text-lavender-600">Emergency</Link>
            <Link href="/login" className="rounded-lg border border-lavender-200 px-3 py-1.5 text-lavender-600 hover:bg-lavender-50">Log in</Link>
            <Link href="/register" className="rounded-lg bg-lavender-500 px-3 py-1.5 text-white hover:bg-lavender-600">Get started</Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-10 sm:py-14">
        <p className="inline-flex rounded-full bg-lavender-100 px-3 py-1 text-xs font-medium text-lavender-600">
          Positioning · LIFEKEY vs ABDM/ABHA
        </p>
        <h1 className="mt-4 max-w-3xl text-3xl font-semibold leading-tight tracking-tight text-slate-900 sm:text-4xl">
          LIFEKEY is not an ABDM/ABHA portal. It is the patient&apos;s own medical memory.
        </h1>
        <p className="mt-4 max-w-3xl text-base leading-relaxed text-slate-600">
          ABDM/ABHA is the national digital health ecosystem — the plumbing for IDs, registries, consent and record
          exchange between providers. LIFEKEY is a different product for a different job: helping one person collect,
          verify, understand and use their medical history, then share it safely when they choose.
        </p>

        <div className="mt-6 rounded-xl border border-sky-100 bg-sky-50 px-4 py-3 text-sm leading-relaxed text-sky-900">
          <strong>The short version:</strong> ABDM/ABHA connects institutions. LIFEKEY helps <em>you</em> remember and act
          on your own health history. LIFEKEY does not issue ABHA IDs, is not a government registry and does not replace
          ABDM. It can coexist with it — an optional connector and FHIR export are bridge points, not our identity.
        </div>

        <section aria-labelledby="compare" className="mt-10">
          <h2 id="compare" className="text-2xl font-semibold text-slate-900">Side by side</h2>
          <p className="mt-1 text-sm text-slate-500">
            A fair comparison of the ecosystem and the personal layer. This demo contains no real ABDM connectivity and
            uses synthetic data only.
          </p>
          <div className="mt-5 overflow-x-auto rounded-2xl border border-lavender-100 bg-white shadow-sm">
            <table className="w-full min-w-[720px] border-collapse text-left text-sm">
              <thead className="bg-lavender-50/60">
                <tr>
                  <th scope="col" className="w-44 px-4 py-3 text-xs font-semibold uppercase tracking-wide text-slate-600"> </th>
                  <th scope="col" className="px-4 py-3 text-xs font-semibold uppercase tracking-wide text-slate-600">ABDM / ABHA ecosystem</th>
                  <th scope="col" className="px-4 py-3 text-xs font-semibold uppercase tracking-wide text-lavender-600">LIFEKEY</th>
                </tr>
              </thead>
              <tbody>
                {COMPARISON.map((row) => (
                  <tr key={row.label} className="border-t border-slate-100 align-top">
                    <th scope="row" className="px-4 py-4 text-xs font-semibold text-slate-700">{row.label}</th>
                    <td className="px-4 py-4 leading-relaxed text-slate-500">{row.abdm}</td>
                    <td className="px-4 py-4 leading-relaxed text-slate-700">{row.lifekey}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section aria-labelledby="pillars" className="mt-12">
          <p className="text-xs font-semibold uppercase tracking-wide text-lavender-600">Where LIFEKEY is deliberately different</p>
          <h2 id="pillars" className="mt-1 text-2xl font-semibold text-slate-900">Six things an ABDM record-exchange portal is not built to do for you</h2>
          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            {PILLARS.map((pillar) => (
              <article key={pillar.title} className="rounded-xl border border-lavender-100 bg-white p-5 shadow-sm">
                <div className="flex items-start gap-3">
                  <span aria-hidden className="text-2xl">{pillar.icon}</span>
                  <div>
                    <h3 className="font-semibold text-slate-900">{pillar.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-slate-600">{pillar.body}</p>
                  </div>
                </div>
              </article>
            ))}
          </div>
        </section>

        <section aria-labelledby="bridge" className="mt-12 rounded-2xl border border-lavender-100 bg-white p-5 shadow-sm sm:p-7">
          <h2 id="bridge" className="text-2xl font-semibold text-slate-900">How ABDM/ABHA fits — optional bridge, never the core</h2>
          <div className="mt-5 grid gap-4 sm:grid-cols-3">
            {[
              ["Works without ABDM", "Core memory, upload, timeline, cited Q&A, appointment prep, sharing and emergency QR all work with no ABHA number, hospital login or ABDM credential."],
              ["Optional connector", "The codebase has a clean ABDM provider seam and FHIR-compatible export so a future compliant integration could import or share records. This is an adapter, not the product."],
              ["Demo-only today", "The default connector is a synthetic sandbox labelled demo. Real ABDM would need NHA HIU/HIP registration, credentials, callbacks and FHIR encryption — none of which are claimed here."],
            ].map(([title, body]) => (
              <div key={title} className="rounded-xl border border-lavender-50 bg-lavender-50/40 p-4">
                <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-slate-600">{body}</p>
              </div>
            ))}
          </div>
        </section>

        <section aria-labelledby="limits" className="mt-10 rounded-2xl border border-amber-200 bg-amber-50 p-5 sm:p-6">
          <h2 id="limits" className="text-lg font-semibold text-amber-950">What LIFEKEY deliberately does not claim</h2>
          <ul className="mt-3 grid gap-2 text-sm leading-relaxed text-amber-950 sm:grid-cols-2">
            <li>• It is not an ABDM/ABHA portal, ABHA issuer, government registry or replacement for national health records.</li>
            <li>• It is not connected to real ABDM, hospitals, labs or your email until a real authorised connector is configured.</li>
            <li>• It does not diagnose, prescribe or replace a qualified clinician. In an emergency, call local emergency services.</li>
            <li>• It is not a medical device and makes no HIPAA/GDPR/DPDP/ABDM certification claim. All bundled data is synthetic.</li>
          </ul>
        </section>

        <div className="mt-10 flex flex-wrap gap-3">
          <Link href="/register" className="rounded-lg bg-lavender-500 px-5 py-2.5 text-sm font-medium text-white hover:bg-lavender-600">Create your LIFEKEY memory</Link>
          <Link href="/login" className="rounded-lg border border-lavender-200 bg-white px-5 py-2.5 text-sm font-medium text-lavender-600 hover:bg-lavender-50">Log in to the demo</Link>
          <Link href="/" className="rounded-lg px-5 py-2.5 text-sm font-medium text-slate-600 hover:bg-lavender-50">Back to home</Link>
        </div>
      </main>

      <footer className="mt-8 border-t border-lavender-100 bg-white">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-5 text-xs text-slate-500">
          <p>LIFEKEY · Patient-owned medical memory · Synthetic demo data only</p>
          <div className="flex flex-wrap gap-4">
            <Link href="/legal/privacy" className="hover:text-lavender-600">Privacy</Link>
            <Link href="/legal/terms" className="hover:text-lavender-600">Terms</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
