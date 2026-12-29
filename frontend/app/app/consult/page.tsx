"use client";
import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Badge, Button, Card, Disclaimer, Field, PageHeader, inputClass } from "@/components/ui";
import { api } from "@/lib/api";

export default function ConsultPage() {
  return <RequireAuth roles={["patient"]}><AppShell><Consult /></AppShell></RequireAuth>;
}

function Consult() {
  const [langs, setLangs] = useState<any[]>([]); const [status, setStatus] = useState<any>(null);
  const [patientLang, setPatientLang] = useState("te"); const [doctorLang, setDoctorLang] = useState("en");
  const [patientConsent, setPatientConsent] = useState(false); const [doctorConsent, setDoctorConsent] = useState(false);
  const [doctorName, setDoctorName] = useState(""); const [consultationId, setConsultationId] = useState<string | null>(null);
  const [turns, setTurns] = useState<any[]>([]);
  const [input, setInput] = useState(""); const [speaker, setSpeaker] = useState<"patient" | "doctor">("patient");
  const [micOn, setMicOn] = useState(false); const [micAvailable, setMicAvailable] = useState(false);
  const [muted, setMuted] = useState(false); const [voiceOn, setVoiceOn] = useState(true);
  const [summary, setSummary] = useState<any>(null); const [summaryNote, setSummaryNote] = useState(""); const [summaryBusy, setSummaryBusy] = useState(false); const [err, setErr] = useState("");
  const [sending, setSending] = useState(false); const [sendingSec, setSendingSec] = useState(0);
  const recogRef = useRef<any>(null);

  useEffect(() => {
    api.languages().then(l => setLangs(l.languages)).catch(() => {});
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    setMicAvailable(!!SR);
    let cancelled = false; let timer: ReturnType<typeof setTimeout> | undefined;
    const loadStatus = async () => {
      try {
        const s = await api.providerStatus();
        if (cancelled) return;
        setStatus(s);
        if (s.translation_warmup === "warming") timer = setTimeout(loadStatus, 4000);
      } catch {}
    };
    // Start loading the offline translation model now so the first send is faster.
    api.consultationWarmup().catch(() => {}).finally(() => { if (!cancelled) loadStatus(); });
    return () => { cancelled = true; if (timer) clearTimeout(timer); };
  }, []);

  useEffect(() => {
    if (!sending) { setSendingSec(0); return; }
    const startedAt = Date.now();
    setSendingSec(0);
    const id = setInterval(() => setSendingSec(Math.floor((Date.now() - startedAt) / 1000)), 1000);
    return () => clearInterval(id);
  }, [sending]);

  async function start() {
    setErr("");
    try {
      const c = await api.startConsultation({ doctor_name: doctorName, patient_language: patientLang, doctor_language: doctorLang, patient_consent: patientConsent, doctor_consent: doctorConsent, reason: "" });
      setConsultationId(c.id); setTurns([]);
    } catch (ex: any) { setErr(ex.message); }
  }

  async function sendTurn() {
    if (!consultationId || !input.trim() || sending) return;
    const originalLang = speaker === "patient" ? patientLang : doctorLang;
    const target = speaker === "patient" ? doctorLang : patientLang;
    setErr(""); setSending(true);
    try {
      const t = await api.addTurn(consultationId, { speaker, original_language: originalLang, original_text: input, target_language: target, consent_confirmed: patientConsent && doctorConsent });
      setTurns(prev => [...prev, t]);
      if (voiceOn && !muted) speak(t.translated_text, target);
      setInput("");
    } catch (ex: any) { setErr(ex?.message || "Could not send this turn. Please check the connection and try again."); }
    finally { setSending(false); }
  }

  function speak(text: string, lang: string) {
    try {
      const synth = window.speechSynthesis;
      if (!synth) return;
      synth.cancel();
      const u = new SpeechSynthesisUtterance(text); u.lang = lang;
      synth.speak(u);
    } catch {}
  }
  function pauseSpeech() { try { window.speechSynthesis.pause(); } catch {} }
  function resumeSpeech() { try { window.speechSynthesis.resume(); } catch {} }

  function toggleMic() {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) { setErr("This browser does not support live speech recognition. Use the “Upload audio” button (server transcription) or type the turn."); return; }
    if (micOn) { recogRef.current?.stop(); setMicOn(false); return; }
    const r = new SR(); r.lang = speaker === "patient" ? patientLang : doctorLang; r.interimResults = false; r.continuous = false;
    r.onresult = (e: any) => { setInput(prev => (prev ? prev + " " : "") + e.results[0][0].transcript); };
    r.onend = () => setMicOn(false);
    r.onerror = () => { setMicOn(false); setErr("Microphone/speech error. Audio capture requires explicit consent."); };
    recogRef.current = r; r.start(); setMicOn(true);
  }

  async function makeSummary() {
    if (!consultationId) return;
    setErr(""); setSummaryBusy(true);
    try { setSummary(await api.consultationSummary(consultationId)); setSummaryNote(""); }
    catch (ex: any) { setErr(ex.message); }
    finally { setSummaryBusy(false); }
  }
  async function confirmSummary() {
    if (!summary) return;
    setErr(""); setSummaryBusy(true);
    try {
      const r = await api.confirmSummary(summary.id, { note: summaryNote.trim() || "Reviewed and confirmed by user" });
      setSummary({ ...summary, status: r.status });
    } catch (ex: any) { setErr(ex.message); }
    finally { setSummaryBusy(false); }
  }

  async function uploadAudio(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]; if (!file) return;
    setErr("");
    if (!patientConsent || !doctorConsent) { setErr("Both consents are required before audio transcription."); e.target.value = ""; return; }
    const fd = new FormData();
    fd.append("file", file);
    fd.append("language", speaker === "patient" ? patientLang : doctorLang);
    fd.append("consent_confirmed", "true");
    try {
      const r = await api.transcribe(fd);
      if (r.text) setInput(prev => (prev ? prev + " " : "") + r.text);
      if (!r.text || r.uncertain) setErr(r.note || "Transcription uncertain — please review before sending.");
    } catch (ex: any) { setErr(ex.message); }
    finally { e.target.value = ""; }
  }

  const langName = (c: string) => langs.find(l => l.code === c)?.name || c;

  return (
    <div>
      <PageHeader title="Multilingual consultation assistant" subtitle="Live text + voice translation. Original preserved separately. Consent first; nothing verified automatically." />
      <Disclaimer />
      {status && (
        <Card className="mt-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={status.simulation_mode ? "warn" : "success"}>{status.simulation_mode ? "No real translation engine" : status.translation_provider}</Badge>
            {status.translation_warmup === "warming" && <Badge tone="warn">loading offline translation model…</Badge>}
            <span className="text-xs text-slate-500">speech: {status.speech_provider} · translation: {status.translation_provider} · tts: {status.tts_provider}</span>
          </div>
          <p className="mt-2 text-xs text-slate-600">{status.honest_status}</p>
          <p className="mt-1 text-xs text-slate-600">{status.human_interpreter_fallback}</p>
          <p className="mt-1 text-xs text-slate-500">Audio capture only after explicit consent · microphone indicator · audio retention off by default · no background listening.</p>
        </Card>
      )}

      <Card className="mt-4">
        <h2 className="mb-3 font-semibold">1. Languages & consent</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Patient language"><select className={inputClass} value={patientLang} onChange={e => setPatientLang(e.target.value)}>{langs.map(l => <option key={l.code} value={l.code}>{l.name} ({l.native})</option>)}</select></Field>
          <Field label="Doctor language"><select className={inputClass} value={doctorLang} onChange={e => setDoctorLang(e.target.value)}>{langs.map(l => <option key={l.code} value={l.code}>{l.name} ({l.native})</option>)}</select></Field>
          <Field label="Doctor name (optional)"><input className={inputClass} value={doctorName} onChange={e => setDoctorName(e.target.value)} /></Field>
        </div>
        <label className="mt-3 flex items-center gap-2 text-sm"><input type="checkbox" checked={patientConsent} onChange={e => setPatientConsent(e.target.checked)} /> I (patient) consent to capture audio/text for this consultation.</label>
        <label className="mt-1 flex items-center gap-2 text-sm"><input type="checkbox" checked={doctorConsent} onChange={e => setDoctorConsent(e.target.checked)} /> The doctor consents to capture for this consultation.</label>
        <div className="mt-3"><Button onClick={start} disabled={!patientConsent || !doctorConsent}>Start consultation</Button></div>
        {err && !consultationId && <p role="alert" className="mt-2 text-sm text-red-700">{err}</p>}
      </Card>

      {consultationId && (
        <>
          <Card className="mt-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="font-semibold">2. Live conversation {micOn && <Badge tone="danger">● microphone on</Badge>}</h2>
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => setVoiceOn(v => !v)}>{voiceOn ? "Voice output on" : "Voice output off"}</Button>
                <Button variant="secondary" onClick={() => setMuted(m => !m)}>{muted ? "Unmute" : "Mute"}</Button>
                <Button variant="secondary" onClick={pauseSpeech}>Pause speech</Button>
                <Button variant="secondary" onClick={resumeSpeech}>Resume</Button>
              </div>
            </div>
            <div className="space-y-3">
              {turns.map((t, i) => (
                <div key={i} className={`rounded-lg p-3 text-sm ${t.speaker === "patient" ? "bg-lavender-50" : "bg-teal-50"}`}>
                  <div className="flex items-center justify-between"><strong>{t.speaker}</strong><Badge tone={t.uncertain ? "warn" : "success"}>{t.uncertain ? "translation uncertain" : `confidence ${(t.confidence ?? 0).toFixed(2)}`}</Badge></div>
                  <p className="mt-1 text-xs text-slate-500">[{langName(t.original_language)}] original: {t.original_text}</p>
                  <p className="mt-1">[{langName(t.target_language)}] translated: {t.translated_text}</p>
                  {t.note && <p className={`mt-1 text-xs ${t.uncertain ? "text-amber-700" : "text-slate-500"}`}>{t.note}</p>}
                  <button className="mt-1 text-xs text-lavender-600 underline" onClick={() => speak(t.translated_text, t.target_language)}>Replay translation</button>
                </div>
              ))}
              {!turns.length && <p className="text-sm text-slate-500">No turns yet. Type or speak.</p>}
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <select className={inputClass + " max-w-[10rem]"} value={speaker} onChange={e => setSpeaker(e.target.value as any)}><option value="patient">Patient speaking</option><option value="doctor">Doctor speaking</option></select>
              <input className={inputClass + " flex-1"} value={input} onChange={e => setInput(e.target.value)} placeholder="Type a turn or use the mic / audio upload…" onKeyDown={e => { if (e.key === "Enter" && !e.nativeEvent.isComposing) { e.preventDefault(); sendTurn(); } }} />
              <Button variant="secondary" onClick={toggleMic} disabled={!micAvailable}>{micOn ? "Stop mic" : "Mic"}</Button>
              <label className="cursor-pointer rounded-lg border border-lavender-200 px-3 py-2 text-sm text-lavender-600 hover:bg-lavender-50">
                Upload audio
                <input type="file" accept="audio/*" className="hidden" onChange={uploadAudio} />
              </label>
              <Button onClick={sendTurn} disabled={sending || !input.trim()}>{sending ? "Translating…" : "Send turn"}</Button>
            </div>
            {sending && (
              <p role="status" className="mt-2 rounded-lg bg-lavender-50 px-3 py-2 text-xs text-slate-700">
                Translating offline…{sendingSec >= 2 ? ` (${sendingSec}s)` : ""}{" "}
                {sendingSec >= 5
                  ? "The local translation model is loading on this computer; the first send after a restart can take up to about 2 minutes. Please keep this page open — your text is kept until it finishes."
                  : "Please wait, your turn is being translated."}
              </p>
            )}
            {err && consultationId && <p role="alert" className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
            <p className="mt-2 text-xs text-slate-500">Type in the selected language&apos;s own script (e.g. తెలుగు, हिन्दी) — the offline model does not translate romanized text such as &quot;naaku thala noppi&quot;; use the mic or Upload audio for speech. Uploaded audio is transcribed in memory and not retained. Original speech transcription is preserved separately from translated text. Unclear medication names/dosages are never invented.</p>
          </Card>

          <Card className="mt-4">
            <h2 className="mb-2 font-semibold">3. Consultation Memory Mode</h2>
            <p className="text-sm text-slate-500">
              LIFEKEY writes a draft summary of this conversation in simple words in <strong>{langName(patientLang)}</strong>.
              You check it first — nothing is saved to your medical memory until you confirm.
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <Button onClick={makeSummary} disabled={summaryBusy}>{summaryBusy && !summary ? "Writing your summary…" : summary ? "Generate a fresh draft" : "Generate draft summary"}</Button>
              {summary && <span className="text-xs text-slate-500">Draft only · not saved yet</span>}
            </div>
            {summary && (
              <div className={`mt-4 rounded-xl border p-4 ${summary.status === "confirmed" ? "border-teal-200 bg-teal-50" : "border-lavender-200 bg-lavender-50/50"}`}>
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-semibold">{summary.status === "confirmed" ? "✓ Saved to your records" : "Please read this draft carefully"}</h3>
                  <Badge tone={summary.status === "confirmed" ? "success" : "warn"}>{summary.status === "confirmed" ? "confirmed" : "draft — not saved"}</Badge>
                </div>
                <div lang={summary.plain_summary_language} className="whitespace-pre-wrap rounded-lg bg-white p-4 text-sm leading-relaxed text-slate-800 shadow-sm">
                  {summary.plain_summary}
                </div>
                {summary.plain_summary_language !== "en" && summary.plain_summary_english && (
                  <details className="mt-2 text-sm">
                    <summary className="cursor-pointer text-lavender-600">Show English version (for doctors / sharing)</summary>
                    <div lang="en" className="mt-2 whitespace-pre-wrap rounded-lg bg-white p-4 text-sm leading-relaxed text-slate-700">{summary.plain_summary_english}</div>
                  </details>
                )}
                {summary.status !== "confirmed" ? (
                  <div className="mt-3 space-y-2">
                    <label className="block text-sm font-medium text-slate-700" htmlFor="summary-note">Anything to add or correct? (optional)</label>
                    <input id="summary-note" className={inputClass} value={summaryNote} onChange={e => setSummaryNote(e.target.value)} placeholder="e.g. The headache started 3 days ago" />
                    <div className="flex flex-wrap gap-2">
                      <Button onClick={confirmSummary} disabled={summaryBusy}>{summaryBusy ? "Saving…" : "Yes, this is correct — save to my records"}</Button>
                    </div>
                    <p className="text-xs text-slate-500">Not right? Generate a fresh draft after adding or correcting the turns above. Nothing is stored until you confirm.</p>
                  </div>
                ) : (
                  <p className="mt-3 text-sm text-teal-800">This summary is now part of your medical memory. You can find it on your Timeline.</p>
                )}
                <details className="mt-3 text-xs text-slate-500">
                  <summary className="cursor-pointer">Technical details (structured data — for developers)</summary>
                  <pre className="mt-2 max-h-72 overflow-auto rounded-lg bg-slate-50 p-2 text-xs">{JSON.stringify(summary.structured, null, 2)}</pre>
                </details>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
