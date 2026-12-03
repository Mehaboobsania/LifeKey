import Link from "next/link";

export default function Home() {
  return (
    <main className="mx-auto max-w-5xl px-4 py-16">
      <div className="text-center">
        <div className="mb-4 text-5xl" aria-hidden>🔑</div>
        <h1 className="text-4xl font-semibold text-slate-800">LIFEKEY</h1>
        <p className="mx-auto mt-3 max-w-2xl text-lg text-slate-600">
          Your patient-owned, AI-powered lifelong medical memory. Connect your history across hospitals,
          doctors and labs; communicate across languages; share safely; stay in control.
        </p>
        <p className="mx-auto mt-3 max-w-2xl rounded-lg bg-amber-50 px-4 py-2 text-sm text-amber-800">
          LIFEKEY organises information from your own records. It is <strong>not medical advice</strong>, not a diagnosis,
          and not a substitute for a qualified clinician. Demo uses synthetic data only.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link href="/register" className="rounded-lg bg-lavender-500 px-5 py-2.5 text-white hover:bg-lavender-600">Get started</Link>
          <Link href="/login" className="rounded-lg border border-lavender-200 bg-white px-5 py-2.5 text-lavender-600 hover:bg-lavender-50">Log in</Link>
          <Link href="/emergency" className="rounded-lg border border-red-200 bg-red-50 px-5 py-2.5 text-red-700 hover:bg-red-100">Emergency access</Link>
        </div>
      </div>

      <div className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[
          ["Lifelong medical memory", "Chronological timeline, documents, medications, labs, surgeries, episodes."],
          ["Intelligent document processing", "Upload PDFs/images; OCR; structured extraction; human review; provenance."],
          ["Medical Memory Integrity Engine", "Duplicate & conflict detection; conflict resolution queue; nothing silently overwritten."],
          ["Medical knowledge graph", "Connect patients, doctors, events, medications, tests, conditions, documents."],
          ["Multilingual consultation", "Live text & voice translation (Telugu, Hindi, Urdu, English, Tamil, Kannada, Malayalam, Bengali…)."],
          ["AI medical-history assistant", "RAG answers grounded in your records, with citations; no diagnosis."],
          ["Patient-controlled sharing", "Grant/revoke doctor, family, caregiver; record-level + temporary access; audit history."],
          ["Emergency QR access", "Secure time-limited emergency profile; logged + notified; revocable."],
          ["Interoperability", "FHIR-compatible export; ABDM/ABHA sandbox adapter; lab & email adapters."],
        ].map(([t, d]) => (
          <div key={t} className="rounded-xl border border-lavender-100 bg-white p-5 shadow-sm">
            <h3 className="font-medium text-slate-800">{t}</h3><p className="mt-1 text-sm text-slate-500">{d}</p>
          </div>
        ))}
      </div>
    </main>
  );
}
