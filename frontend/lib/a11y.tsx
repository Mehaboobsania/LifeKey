"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

interface A11yCtx {
  largeText: boolean; highContrast: boolean; readAloud: boolean; plainLanguage: boolean;
  setLargeText: (v: boolean) => void; setHighContrast: (v: boolean) => void; setReadAloud: (v: boolean) => void; setPlainLanguage: (v: boolean) => void;
  speak: (text: string) => void;
}

const Ctx = createContext<A11yCtx>(null as any);

export function A11yProvider({ children }: { children: React.ReactNode }) {
  const [largeText, setLargeTextS] = useState(false);
  const [highContrast, setHighContrastS] = useState(false);
  const [readAloud, setReadAloudS] = useState(false);
  const [plainLanguage, setPlainLanguageS] = useState(false);

  useEffect(() => {
    try {
      setLargeTextS(localStorage.getItem("lk_largetext") === "1");
      setHighContrastS(localStorage.getItem("lk_contrast") === "1");
      setReadAloudS(localStorage.getItem("lk_readaloud") === "1");
      setPlainLanguageS(localStorage.getItem("lk_plain") === "1");
    } catch {}
  }, []);

  useEffect(() => {
    const el = document.documentElement;
    el.classList.toggle("lk-large-text", largeText);
    el.classList.toggle("lk-high-contrast", highContrast);
    el.classList.toggle("lk-plain-language", plainLanguage);
  }, [largeText, highContrast, plainLanguage]);

  const persist = (k: string, v: boolean) => { try { localStorage.setItem(k, v ? "1" : "0"); } catch {} };
  const setLargeText = useCallback((v: boolean) => { setLargeTextS(v); persist("lk_largetext", v); }, []);
  const setHighContrast = useCallback((v: boolean) => { setHighContrastS(v); persist("lk_contrast", v); }, []);
  const setReadAloud = useCallback((v: boolean) => { setReadAloudS(v); persist("lk_readaloud", v); }, []);
  const setPlainLanguage = useCallback((v: boolean) => { setPlainLanguageS(v); persist("lk_plain", v); }, []);

  const speak = useCallback((text: string) => {
    try { const s = window.speechSynthesis; if (!s) return; s.cancel(); const u = new SpeechSynthesisUtterance(text); s.speak(u); } catch {}
  }, []);

  return <Ctx.Provider value={{ largeText, highContrast, readAloud, plainLanguage, setLargeText, setHighContrast, setReadAloud, setPlainLanguage, speak }}>{children}</Ctx.Provider>;
}

export function useA11y() { return useContext(Ctx); }

export function A11yControls() {
  const a = useA11y();
  return (
    <div className="flex flex-wrap gap-3 text-xs" role="group" aria-label="Accessibility">
      <label className="flex items-center gap-1"><input type="checkbox" checked={a.largeText} onChange={e => a.setLargeText(e.target.checked)} /> Large text</label>
      <label className="flex items-center gap-1"><input type="checkbox" checked={a.highContrast} onChange={e => a.setHighContrast(e.target.checked)} /> High contrast</label>
      <label className="flex items-center gap-1"><input type="checkbox" checked={a.readAloud} onChange={e => a.setReadAloud(e.target.checked)} /> Read aloud</label>
      <label className="flex items-center gap-1"><input type="checkbox" checked={a.plainLanguage} onChange={e => a.setPlainLanguage(e.target.checked)} /> Plain language</label>
      <button type="button" className="underline" onClick={() => a.speak("Read aloud is available for page text where supported.")}>Test voice</button>
    </div>
  );
}
