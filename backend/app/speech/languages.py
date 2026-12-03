"""Supported language registry.

Prioritised Indian languages + English; designed to expand. Codes are BCP-47-ish.
"""
from __future__ import annotations

LANGUAGES = [
    {"code": "en", "name": "English", "native": "English"},
    {"code": "te", "name": "Telugu", "native": "తెలుగు"},
    {"code": "hi", "name": "Hindi", "native": "हिन्दी"},
    {"code": "ur", "name": "Urdu", "native": "اردو"},
    {"code": "ta", "name": "Tamil", "native": "தமிழ்"},
    {"code": "kn", "name": "Kannada", "native": "ಕನ್ನಡ"},
    {"code": "ml", "name": "Malayalam", "native": "മലയാളം"},
    {"code": "bn", "name": "Bengali", "native": "বাংলা"},
    {"code": "mr", "name": "Marathi", "native": "मराठी"},
    {"code": "gu", "name": "Gujarati", "native": "ગુજરાતી"},
    {"code": "pa", "name": "Punjabi", "native": "ਪੰਜਾਬੀ"},
    {"code": "or", "name": "Odia", "native": "ଓଡ଼ିଆ"},
    {"code": "as", "name": "Assamese", "native": "অসমীয়া"},
]

LANGUAGE_CODES = {lang["code"] for lang in LANGUAGES}

PRIORITY_CODES = ["te", "hi", "ur", "en", "ta", "kn", "ml", "bn"]

# A tiny built-in medical glossary for honest *demonstration* in simulation mode.
# This is NOT a real translation engine. It only maps a handful of key phrases.
DEMO_GLOSSARY = {
    "en": {
        "hello": {"te": "నమస్తే", "hi": "नमस्ते", "ta": "வணக்கம்", "kn": "ನಮಸ್ಕಾರ", "ml": "നമസ്കാരം", "bn": "নমস্কার", "ur": "السلام علیکم"},
        "i have pain": {"te": "నాకు నొప్పి ఉంది", "hi": "मुझे दर्द है", "ta": "எனக்கு வலி இருக்கிறது", "kn": "ನನಗೆ ನೋವು ಇದೆ", "ml": "എനിക്ക് വേദനയുണ്ട്", "bn": "আমার ব্যথা আছে", "ur": "مجھے درد ہے"},
        "headache": {"te": "తలనొప్పి", "hi": "सिरदर्द", "ta": "தலைவலி", "kn": "ತಲೆನೋವು", "ml": "തലവേദന", "bn": "মাথাব্যথা", "ur": "سر درد"},
        "fever": {"te": "జ్వరం", "hi": "बुखार", "ta": "காய்ச்சல்", "kn": "ಜ್ವರ", "ml": "പനി", "bn": "জ্বর", "ur": "بخار"},
        "allergy": {"te": "అలెర్జీ", "hi": "एलर्जी", "ta": "ஒவ்வாமை", "kn": "ಅಲರ್ಜಿ", "ml": "അലർജി", "bn": "অ্যালার্জি", "ur": "الرجی"},
        "medication": {"te": "మందు", "hi": "दवा", "ta": "மருந்து", "kn": "ಔಷಧಿ", "ml": "മരുന്ന്", "bn": "ওষুধ", "ur": "دوا"},
        "how are you": {"te": "మీరు ఎలా ఉన్నారు", "hi": "आप कैसे हैं", "ta": "நீங்கள் எப்படி இருக்கிறீர்கள்", "kn": "ನೀವು ಹೇಗಿದ್ದೀರಿ", "ml": "നിങ്ങൾ എങ്ങനെയുണ്ട്", "bn": "আপনি কেমন আছেন", "ur": "آپ کیسے ہیں"},
    }
}


def language_name(code: str) -> str:
    for lang in LANGUAGES:
        if lang["code"] == code:
            return lang["name"]
    return code
