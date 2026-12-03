"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

// Frontend i18n foundation. UI English-first; key strings localized in 8 languages.
// Consultation translation uses the backend engine; this is UI chrome only.
export const UI_LANGS = [
  { code: "en", name: "English" }, { code: "te", name: "తెలుగు" }, { code: "hi", name: "हिन्दी" },
  { code: "ur", name: "اردو" }, { code: "ta", name: "தமிழ்" }, { code: "kn", name: "ಕನ್ನಡ" },
  { code: "ml", name: "മലയാളം" }, { code: "bn", name: "বাংলা" },
];

type Dict = Record<string, string>;

const EN: Dict = {
  app: "LIFEKEY", home: "Home", login: "Log in", logout: "Log out", register: "Create account",
  dashboard: "Dashboard", profile: "Profile", identity: "Identity & QR", timeline: "Timeline",
  documents: "Documents", smartScan: "Smart scan", askAI: "Ask AI", consultation: "Consultation",
  emergency: "Emergency", sharing: "Sharing", family: "Family", conflicts: "Conflicts",
  completeness: "Completeness", briefs: "Briefs", notifications: "Notifications", audit: "Audit",
  export: "Export", settings: "Settings", language: "Language", save: "Save",
  notMedicalAdvice: "Information from your own records; not medical advice; 'not documented' is not 'does not exist'.",
  upload: "Upload & process", grantAccess: "Grant access", revoke: "Revoke", accept: "Accept", confirm: "Confirm", reject: "Reject",
};

const TRANSLATIONS: Record<string, Dict> = {
  en: EN,
  te: { ...EN, home: "హోమ్", login: "లాగిన్", logout: "లాగ్ అవుట్", dashboard: "డాష్‌బోర్డ్", profile: "ప్రొఫైల్", timeline: "టైమ్‌లైన్", documents: "పత్రాలు", smartScan: "స్కాన్", askAI: "AI ని అడగండి", consultation: "సంప్రదింపు", emergency: "అత్యవసరం", sharing: "పంచుకోవడం", family: "కుటుంబం", conflicts: "విభేదాలు", notifications: "నోటిఫికేషన్‌లు", audit: "ఆడిట్", export: "ఎగుమతి", settings: "సెట్టింగ్‌లు", language: "భాష", save: "సేవ్", accept: "అంగీకరించు", confirm: "ధృవీకరించు", reject: "తిరస్కరించు", revoke: "రద్దు", upload: "అప్‌లోడ్ & ప్రాసెస్" },
  hi: { ...EN, home: "होम", login: "लॉग इन", logout: "लॉग आउट", dashboard: "डैशबोर्ड", profile: "प्रोफ़ाइल", timeline: "समयरेखा", documents: "दस्तावेज़", smartScan: "स्कैन", askAI: "AI से पूछें", consultation: "परामर्श", emergency: "आपातकाल", sharing: "साझा करना", family: "परिवार", conflicts: "विवाद", notifications: "सूचनाएं", audit: "ऑडिट", export: "निर्यात", settings: "सेटिंग्स", language: "भाषा", save: "सहेजें", accept: "स्वीकार", confirm: "पुष्टि", reject: "अस्वीकार", revoke: "रद्द", upload: "अपलोड & प्रोसेस" },
  ur: { ...EN, home: "ہوم", login: "لاگ ان", logout: "لاگ آؤٹ", dashboard: "ڈیش بورڈ", profile: "پروفائل", timeline: "ٹائم لائن", documents: "دستاویزات", smartScan: "اسکین", askAI: "AI سے پوچھیں", consultation: "مشاورت", emergency: "ہنگامی", sharing: "اشتراک", family: "خاندان", conflicts: "تنازعات", notifications: "اطلاعات", audit: "آڈٹ", export: "برآمد", settings: "ترتیبات", language: "زبان", save: "محفوظ", accept: "قبول", confirm: "تصدیق", reject: "مسترد", revoke: "منسوخ", upload: "اپ لوڈ & پروسیس" },
  ta: { ...EN, home: "முகப்பு", login: "உள்நுழை", logout: "வெளியேறு", dashboard: "டாஷ்போர்டு", profile: "சுயவிவரம்", timeline: "காலவரிசை", documents: "ஆவணங்கள்", smartScan: "ஸ்கேன்", askAI: "AI இடம் கேள்", consultation: "ஆலோசனை", emergency: "அவசரம்", sharing: "பகிர்வு", family: "குடும்பம்", conflicts: "முரண்பாடுகள்", notifications: "அறிவிப்புகள்", audit: "தணிக்கை", export: "ஏற்றுமதி", settings: "அமைப்புகள்", language: "மொழி", save: "சேமி", accept: "ஏற்க", confirm: "உறுதி", reject: "நிராகரி", revoke: "ரத்து", upload: "பதிவேற்றம் & செயல்முறை" },
  kn: { ...EN, home: "ಮುಖಪುಟ", login: "ಲಾಗಿನ್", logout: "ಲಾಗ್ ಔಟ್", dashboard: "ಡ್ಯಾಶ್‌ಬೋರ್ಡ್", profile: "ಪ್ರೊಫೈಲ್", timeline: "ಟೈಮ್‌ಲೈನ್", documents: "ದಾಖಲೆಗಳು", smartScan: "ಸ್ಕ್ಯಾನ್", askAI: "AI ಕೇಳಿ", consultation: "ಸಮಾಲೋಚನೆ", emergency: "ತುರ್ತು", sharing: "ಹಂಚಿಕೆ", family: "ಕುಟುಂಬ", conflicts: "ಸಂಘರ್ಷಗಳು", notifications: "ಸೂಚನೆಗಳು", audit: "ಆಡಿಟ್", export: "ರಫ್ತು", settings: "ಸೆಟ್ಟಿಂಗ್‌ಗಳು", language: "ಭಾಷೆ", save: "ಉಳಿಸಿ", accept: "ಸ್ವೀಕರಿಸಿ", confirm: "ದೃಢೀಕರಿಸಿ", reject: "ತಿರಸ್ಕರಿಸಿ", revoke: "ರದ್ದು", upload: "ಅಪ್‌ಲೋಡ್ & ಪ್ರಕ್ರಿಯೆ" },
  ml: { ...EN, home: "ഹോം", login: "ലോഗിൻ", logout: "ലോഗൗട്ട്", dashboard: "ഡാഷ്‌ബോർഡ്", profile: "പ്രൊഫൈൽ", timeline: "ടൈംലൈൻ", documents: "രേഖകൾ", smartScan: "സ്കാൻ", askAI: "AI ചോദിക്കൂ", consultation: "കൺസൾട്ടേഷൻ", emergency: "അടിയന്തരം", sharing: "പങ്കിടൽ", family: "കുടുംബം", conflicts: "വൈരുദ്ധ്യങ്ങൾ", notifications: "അറിയിപ്പുകൾ", audit: "ഓഡിറ്റ്", export: "കയറ്റുമതി", settings: "ക്രമീകരണങ്ങൾ", language: "ഭാഷ", save: "സേവ്", accept: "സ്വീകരിക്കുക", confirm: "സ്ഥിരീകരിക്കുക", reject: "നിരസിക്കുക", revoke: "റദ്ദാക്കുക", upload: "അപ്‌ലോഡ് & പ്രോസസ്" },
  bn: { ...EN, home: "হোম", login: "লগইন", logout: "লগআউট", dashboard: "ড্যাশবোর্ড", profile: "প্রোফাইল", timeline: "টাইমলাইন", documents: "নথি", smartScan: "স্ক্যান", askAI: "AI কে জিজ্ঞাসা", consultation: "পরামর্শ", emergency: "জরুরি", sharing: "শেয়ারিং", family: "পরিবার", conflicts: "দ্বন্দ্ব", notifications: "বিজ্ঞপ্তি", audit: "অডিট", export: "রপ্তানি", settings: "সেটিংস", language: "ভাষা", save: "সংরক্ষণ", accept: "গ্রহণ", confirm: "নিশ্চিত", reject: "প্রত্যাখ্যান", revoke: "বাতিল", upload: "আপলোড & প্রক্রিয়া" },
};

interface I18nCtx { lang: string; setLang: (l: string) => void; t: (key: string) => string; }

const Ctx = createContext<I18nCtx>({ lang: "en", setLang: () => {}, t: (k) => k });

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState("en");
  useEffect(() => {
    const saved = typeof window !== "undefined" ? window.localStorage.getItem("lifekey_lang") : null;
    if (saved) setLangState(saved);
  }, []);
  const setLang = useCallback((l: string) => { setLangState(l); try { window.localStorage.setItem("lifekey_lang", l); } catch {} }, []);
  const t = useCallback((key: string) => (TRANSLATIONS[lang] || EN)[key] ?? EN[key] ?? key, [lang]);
  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>;
}

export function useI18n() { return useContext(Ctx); }

export function LanguageSwitcher() {
  const { lang, setLang, t } = useI18n();
  return (
    <label className="flex items-center gap-1 text-xs text-slate-500">
      <span className="sr-only">{t("language")}</span>
      <select aria-label={t("language")} value={lang} onChange={e => setLang(e.target.value)} className="rounded-lg border border-slate-300 px-2 py-1 text-xs">
        {UI_LANGS.map(l => <option key={l.code} value={l.code}>{l.name}</option>)}
      </select>
    </label>
  );
}
