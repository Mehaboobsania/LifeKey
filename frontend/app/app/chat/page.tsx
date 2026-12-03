"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, Disclaimer, Field, PageHeader, inputClass, verificationTone, Badge } from "@/components/ui";
import { api } from "@/lib/api";

const EXAMPLES = [
  "What medications were recorded in my last consultation?",
  "Show my blood test results from last year.",
  "What changed between my January and June reports?",
  "Which allergies are documented?",
  "When was my last recorded hospitalisation?",
  "What did the doctor mention during my previous consultation?",
  "Which medical records are missing?",
  "Show my medical history for the past two years.",
];

export default function ChatPage() {
  return <RequireAuth roles={["patient", "doctor", "family_member", "caregiver"]}><AppShell><Chat /></AppShell></RequireAuth>;
}

function Chat() {
  const [q, setQ] = useState(""); const [convId, setConvId] = useState<string | undefined>();
  const [messages, setMessages] = useState<any[]>([]); const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<any>(null);
  useEffect(() => { api.aiStatus().then(setStatus).catch(() => {}); }, []);

  async function ask(question: string) {
    if (!question.trim()) return;
    setBusy(true);
    const userMsg = { role: "user", content: question };
    setMessages(m => [...m, userMsg]);
    try {
      const res = await api.aiChat(question, convId);
      setConvId(res.conversation_id);
      setMessages(m => [...m, { role: "assistant", content: res.answer, citations: res.citations, provider: res.ai_provider, grounded: res.grounded, info: res.information_available }]);
    } catch (ex: any) { setMessages(m => [...m, { role: "assistant", content: "Error: " + ex.message }]); }
    finally { setBusy(false); setQ(""); }
  }

  return (
    <div>
      <PageHeader title="Medical history assistant" subtitle="Answers grounded in your authorised records, with citations. Not medical advice." />
      <Disclaimer />
      {status && <p className="mt-3 text-xs text-slate-500">AI provider: {status.ai_provider}. {status.not_medical_advice}</p>}

      <Card className="mt-4">
        <div className="max-h-[55vh] space-y-4 overflow-y-auto">
          {messages.map((m, i) => (
            <div key={i} className={m.role === "user" ? "text-right" : ""}>
              <div className={`inline-block max-w-[85%] rounded-xl px-3 py-2 text-sm ${m.role === "user" ? "bg-lavender-500 text-white" : "bg-slate-100 text-slate-800"}`}>
                <p className="whitespace-pre-wrap">{m.content}</p>
              </div>
              {m.role === "assistant" && m.citations?.length > 0 && (
                <details className="mt-1 text-left text-xs text-slate-500">
                  <summary>Sources ({m.citations.length})</summary>
                  <ul className="mt-1 space-y-1">
                    {m.citations.map((c: any, j: number) => (
                      <li key={j}>[{j + 1}] {c.document_title || c.document_id || c.verification_status} · {c.source_date || "n/a"} · <Badge tone={verificationTone(c.verification_status)}>{c.verification_status}</Badge> {c.page ? `p.${c.page}` : ""}</li>
                    ))}
                  </ul>
                </details>
              )}
            </div>
          ))}
          {!messages.length && <p className="text-sm text-slate-500">Ask a question about your medical history. Try an example below.</p>}
        </div>
        <form onSubmit={e => { e.preventDefault(); ask(q); }} className="mt-4 flex gap-2">
          <input className={inputClass} value={q} onChange={e => setQ(e.target.value)} placeholder="Ask about your records…" />
          <Button type="submit" disabled={busy}>{busy ? "…" : "Ask"}</Button>
        </form>
      </Card>

      <Card className="mt-4">
        <h2 className="mb-2 text-sm font-semibold">Example questions</h2>
        <div className="flex flex-wrap gap-2">{EXAMPLES.map(ex => <button key={ex} onClick={() => ask(ex)} className="rounded-lg border border-lavender-200 px-2.5 py-1 text-xs text-lavender-600 hover:bg-lavender-50">{ex}</button>)}</div>
      </Card>
    </div>
  );
}
