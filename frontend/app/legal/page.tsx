export default function Legal() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-12 text-sm text-slate-700">
      <h1 className="text-2xl font-semibold text-slate-800">Legal</h1>
      <ul className="mt-4 list-disc space-y-1 pl-5">
        <li><a className="text-lavender-600 underline" href="/legal/privacy">Privacy Policy</a></li>
        <li><a className="text-lavender-600 underline" href="/legal/terms">Terms of Service</a></li>
      </ul>
      <p className="mt-4 rounded-lg bg-amber-50 p-3 text-amber-800">LIFEKEY is not medical advice, not a medical device, and not a substitute for a clinician. For real-world use, replace these templates with counsel-reviewed policies for your jurisdiction.</p>
    </main>
  );
}
