// Build phone-reachable absolute URLs for emergency QR codes.
// A phone cannot open "http://localhost:3000": localhost on the phone is the phone.
// Priority: user override (this browser) > backend phone-reachable qr_url (which
// honours PUBLIC_BASE_URL / the request origin / LAN auto-detection) > non-loopback
// page origin > backend qr_base_url > page origin.

const OVERRIDE_KEY = "lifekey_qr_base_url";

export function getQrBaseOverride(): string {
  if (typeof window === "undefined") return "";
  try { return window.localStorage.getItem(OVERRIDE_KEY) || ""; } catch { return ""; }
}

export function saveQrBaseOverride(value: string) {
  if (typeof window === "undefined") return;
  try {
    if (value) window.localStorage.setItem(OVERRIDE_KEY, value);
    else window.localStorage.removeItem(OVERRIDE_KEY);
  } catch {}
}

export function normalizeBaseUrl(raw: string): string {
  let value = (raw || "").trim();
  if (!value) return "";
  if (!/^https?:\/\//i.test(value)) value = "http://" + value;
  try {
    const u = new URL(value);
    if (!u.hostname) return "";
    const path = u.pathname.replace(/\/+$/, "");
    return (u.origin + path).replace(/\/+$/, "");
  } catch {
    return "";
  }
}

export function isLoopbackBaseUrl(url: string): boolean {
  try {
    const parsed = new URL(/^https?:\/\//i.test(url) ? url : "http://" + url);
    const host = parsed.hostname.toLowerCase().replace(/^\[|\]$/g, "");
    return host === "localhost" || host.endsWith(".localhost") || host === "::1"
      || host === "::" || host === "0.0.0.0" || host.startsWith("127.");
  } catch {
    return true;
  }
}

function originOf(url: string | null | undefined): string {
  if (!url) return "";
  try { return new URL(url).origin; } catch { return ""; }
}

export function effectiveQrBase(qr: any, browserOrigin: string, override?: string): string {
  const saved = override !== undefined ? override : getQrBaseOverride();
  if (saved) return saved.replace(/\/+$/, "");
  // The backend knows the configured PUBLIC_BASE_URL and the real request origin.
  // Prefer its phone-reachable URL over the browser's current origin (which may be
  // a LAN address or localhost when the portal is opened on this PC).
  const fromQr = originOf(qr?.qr_url);
  if (fromQr && !isLoopbackBaseUrl(fromQr)) return fromQr;
  if (browserOrigin && !isLoopbackBaseUrl(browserOrigin)) return browserOrigin.replace(/\/+$/, "");
  const base = normalizeBaseUrl(qr?.qr_base_url || "");
  if (base && !isLoopbackBaseUrl(base)) return base;
  return fromQr || base || browserOrigin;
}

export function emergencyQrUrl(qr: any, browserOrigin: string, override?: string): string {
  if (!qr) return "";
  const base = effectiveQrBase(qr, browserOrigin, override);
  const path = qr.access_url || (qr.token ? `/emergency?token=${qr.token}` : "");
  if (!base || !path) return "";
  return `${base.replace(/\/+$/, "")}${path.startsWith("/") ? path : "/" + path}`;
}
