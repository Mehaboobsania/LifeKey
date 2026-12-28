import Link from "next/link";

const DIFFERENCES = [
  {
    label: "Starting point",
    abdm: "Records created and shared by ABDM-registered hospitals, labs and doctors.",
    lifekey: "The PDFs, photos and paper prescriptions you already have — even if no hospital is connected.",
  },
  {
    label: "Centre of the product",
    abdm: "National health IDs, registries and consent-based exchange across the health system.",
    lifekey: "Your personal medical timeline: what happened, what it means, who can see it and what to do next.",
  },
  {
    label: "What it adds",
    abdm: "Interoperable record exchange between participating providers.",
    lifekey: "Provenance, conflict resolution, cited AI answers, multilingual visit prep, caregiver sharing and an emergency layer.",
  },
];

export default function Home() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <header className="border-b border-lavender-100 bg-white/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <Link href="/" className="flex items-center gap-2 font-semibold text-lavender-600">
            <span aria-hidden className="text-xl">🔑</span> LIFEKEY
          </Link>
          <nav aria-label="Main" className="flex flex-wrap items-center gap-2 text-sm">
            <Link href="/why-lifekey" className="rounded-lg px-3 py-1.5 text-slate-600 hover:bg-lavender-50 hover:text-lavender-600">Why LIFEKEY</Link>
            <Link href="/emergency" className="rounded-lg px-3 py-1.5 text-slate-600 hover:bg-lavender-50 hover:text-lavender-600">Emergency</Link>
            <Link href="/login" className="rounded-lg border border-lavender-200 px-3 py-1.5 text-lavender-600 hover:bg-lavender-50">Log in</Link>
            <Link href="/register" className="rounded-lg bg-lavender-500 px-3 py-1.5 text-white hover:bg-lavender-600">Get started</Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4">
        <section className="grid items-center gap-10 py-12 lg:grid-cols-[1.15fr_0.85fr] lg:py-16">
          <div>
            <p className="inline-flex rounded-full bg-lavender-100 px-3 py-1 text-xs font-medium text-lavender-600">
              Personal medical memory · not an ABDM/ABHA portal
            </p>
            <h1 className="mt-5 text-4xl font-semibold leading-tight tracking-tight text-slate-900 sm:text-5xl">
              Your medical history,
              <span className="block text-lavender-600">finally in one place — and yours to control.</span>
            </h1>
            <p className="mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
              LIFEKEY is a personal medical memory for you and your family. Start with the documents you already have.
              It reads them, shows the source of every fact, flags conflicts, helps you understand your records in your
              language, and gives you a controlled way to share them or get help in an emergency.
            </p>
            <p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-500">
              No ABHA number, hospital login or ABDM connection is required. LIFEKEY does not issue ABHA IDs, replace
              government health records, or diagnose you.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link href="/register" className="rounded-lg bg-lavender-500 px-5 py-2.5 text-sm font-medium text-white hover:bg-lavender-600">Create your memory</Link>
              <Link href="/why-lifekey" className="rounded-lg border border-lavender-200 bg-white px-5 py-2.5 text-sm font-medium text-lavender-600 hover:bg-lavender-50">Compare with ABDM/ABHA</Link>
              <Link href="/emergency" className="rounded-lg border border-red-200 bg-red-50 px-5 py-2.5 text-sm font-medium text-red-700 hover:bg-red-100">Emergency access</Link>
            </div>
            <p className="mt-6 rounded-lg bg-amber-50 px-4 py-2.5 text-xs leading-relaxed text-amber-900">
              <strong>Demo / educational project.</strong> Uses synthetic data only. It organises information from records; it is not
              medical advice, not a diagnosis and not a medical device.
            </p>
          </div>

          <aside className="rounded-2xl border border-lavender-100 bg-white p-5 shadow-sm sm:p-6">
            <p className="text-xs font-semibold uppercase tracking-wide text-lavender-600">One person&apos;s memory layer</p>
            <h2 className="mt-2 text-xl font-semibold text-slate-900">Built around your life, not a national registry</h2>
            <div className="mt-5 space-y-3">
              {[
                ["📄", "Start anywhere", "Upload a photo or PDF from any clinic, lab or old prescription."],
                ["🔍", "Memory that shows its work", "Every fact keeps its source. Conflicts are surfaced, not silently overwritten."],
                ["🗣️", "Understand your records", "Cited questions, appointment prep and multilingual consultation support."],
                ["🚨", "Emergency help that works for bystanders", "A patient-controlled snapshot on QR scan, a PIN-protected fuller profile and an offline card."],
              ].map(([icon, title, body]) => (
                <div key={title} className="flex gap-3 rounded-xl border border-lavender-50 bg-lavender-50/40 p-3">
                  <span aria-hidden className="text-xl">{icon}</span>
                  <div>
                    <p className="text-sm font-medium text-slate-800">{title}</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{body}</p>
                  </div>
                </div>
              ))}
            </div>
          </aside>
        </section>

        <section aria-labelledby="difference-heading" className="rounded-2xl border border-lavender-100 bg-white p-5 shadow-sm sm:p-8">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-lavender-600">LIFEKEY is different by design</p>
              <h2 id="difference-heading" className="mt-1 text-2xl font-semibold text-slate-900">
                ABDM/ABHA connects the system. LIFEKEY remembers for you.
              </h2>
              <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-600">
                ABDM/ABHA is India&apos;s government-led digital health ecosystem: health IDs, registries, consent and
                record exchange between participating providers. LIFEKEY is a different thing: a patient-owned memory
                and action layer that works from the records you already hold.
              </p>
            </div>
            <Link href="/why-lifekey" className="shrink-0 rounded-lg border border-lavender-200 px-4 py-2 text-sm font-medium text-lavender-600 hover:bg-lavender-50">
              See the full comparison →
            </Link>
          </div>

          <div className="mt-6 overflow-x-auto">
            <table className="w-full min-w-[640px] border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                  <th className="w-36 py-2 pr-4 font-medium"> </th>
                  <th className="py-2 pr-4 font-medium">ABDM / ABHA ecosystem</th>
                  <th className="py-2 font-medium text-lavender-600">LIFEKEY</th>
                </tr>
              </thead>
              <tbody>
                {DIFFERENCES.map((row) => (
                  <tr key={row.label} className="border-b border-slate-100 align-top">
                    <th className="py-3 pr-4 text-xs font-semibold text-slate-700">{row.label}</th>
                    <td className="py-3 pr-4 text-slate-500">{row.abdm}</td>
                    <td className="py-3 font-medium text-slate-700">{row.lifekey}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-6 rounded-xl border border-sky-100 bg-sky-50 px-4 py-3 text-sm leading-relaxed text-sky-900">
            <strong>ABDM/ABHA is optional here — not our identity.</strong> LIFEKEY&apos;s core works without it. A clearly-labelled
            ABDM sandbox connector and FHIR export exist as a bridge for the future; this demo does not connect to real ABDM
            and does not claim to.
          </div>
        </section>

        <section aria-labelledby="features-heading" className="py-12">
          <p className="text-xs font-semibold uppercase tracking-wide text-lavender-600">What you can actually do</p>
          <h2 id="features-heading" className="mt-1 text-2xl font-semibold text-slate-900">A medical memory, not a record locker</h2>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              ["Start with any record", "Upload PDFs or photos from any hospital, lab, pharmacy or paper prescription. No facility integration or ABHA needed."],
              ["A memory that shows its work", "OCR and extraction stay reviewable. Every fact keeps its source and verification status. Duplicates and conflicts go to a resolution queue."],
              ["Grounded AI, in your language", "Ask questions about your own documented history and get cited answers. No diagnosis, no invented facts."],
              ["Arrive prepared", "Turn your records into a doctor-ready appointment brief with your questions, recent results and unresolved gaps."],
              ["Share on your terms", "Give a doctor, family member or caregiver exactly the access they need — with expiry, revocation, audit history and consent receipts."],
              ["Emergency help beyond the hospital", "A bystander can scan your QR for a patient-controlled basic snapshot. A PIN or signed-in professional unlocks the fuller profile; an offline card works without internet."],
            ].map(([title, body]) => (
              <article key={title} className="rounded-xl border border-lavender-100 bg-white p-5 shadow-sm">
                <h3 className="font-medium text-slate-900">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-500">{body}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="mb-12 rounded-2xl bg-lavender-600 px-6 py-8 text-white sm:px-8">
          <div className="flex flex-wrap items-center justify-between gap-5">
            <div className="max-w-2xl">
              <h2 className="text-2xl font-semibold">Bring the records you already have.</h2>
              <p className="mt-2 text-sm leading-relaxed text-lavender-100">
                Explore LIFEKEY with a synthetic demo patient — uploads, timeline, memory insights, emergency QR and
                sharing all work locally. ABDM/ABHA is not required.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link href="/register" className="rounded-lg bg-white px-5 py-2.5 text-sm font-medium text-lavender-600 hover:bg-lavender-50">Get started</Link>
              <Link href="/login" className="rounded-lg border border-white/40 px-5 py-2.5 text-sm font-medium text-white hover:bg-white/10">Use demo account</Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-lavender-100 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-5 text-xs text-slate-500">
          <p>LIFEKEY · Patient-owned medical memory · Synthetic demo data only</p>
          <div className="flex flex-wrap gap-4">
            <Link href="/why-lifekey" className="hover:text-lavender-600">Why LIFEKEY</Link>
            <Link href="/legal/privacy" className="hover:text-lavender-600">Privacy</Link>
            <Link href="/legal/terms" className="hover:text-lavender-600">Terms</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
