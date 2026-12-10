export default function Privacy() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-12 text-sm text-slate-700">
      <h1 className="text-2xl font-semibold text-slate-800">Privacy Policy (template)</h1>
      <p className="mt-2 text-xs text-slate-500">Placeholder for real-world use. Have counsel review + localize. Not legal advice.</p>
      <div className="mt-4 space-y-3 leading-relaxed">
        <p><strong>1. Data collected.</strong> Account info; patient-entered medical info; uploaded documents; extracted facts; consultation transcripts; audio only if a provider is configured + explicitly consented; consent + audit + notification logs.</p>
        <p><strong>2. Patient ownership + purpose.</strong> You own your data. Used to provide LIFEKEY features; AI processing sends minimum-necessary content to configured providers <em>only</em> when you enable them; no training on your data claimed. No secrets.</p>
        <p><strong>3. Sharing + consent.</strong> Access is patient-controlled; scope + record + expiry; revocable; audit. Emergency access only as permitted, time-limited, logged, notified.</p>
        <p><strong>4. Retention + deletion.</strong> You can delete permitted records + request deletion + export; retention policy; backups.</p>
        <p><strong>5. Security.</strong> Encryption in transit (deployed); optional at-rest; access control; audit. No regulatory-compliance claim.</p>
        <p><strong>6. Third-party providers.</strong> AI/OCR/speech/translation/ABDM/lab/email/S3 — only when configured + authorised; processor agreements required; data residency.</p>
        <p><strong>7. Rights.</strong> Access, correct, export, delete, restrict, object, consent withdrawal, complaint.</p>
        <p><strong>8. Contact + jurisdiction.</strong> Fill in DPO + region (HIPAA/GDPR/DPDP/…).</p>
      </div>
    </main>
  );
}
