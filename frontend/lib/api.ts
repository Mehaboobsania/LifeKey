// Typed-ish API client. Token stored in localStorage. No secrets in source.
// Default (""): same-origin /api/v1, proxied server-side by Next.js rewrites to
// the backend. That keeps the app working from a phone via a LAN IP or tunnel,
// where "localhost" would point at the phone itself. An explicit
// NEXT_PUBLIC_API_URL still overrides this.
const API_URL = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");
const API_PREFIX = "/api/v1";

export const TOKEN_KEY = "lifekey_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}
export function setToken(t: string | null) {
  if (typeof window === "undefined") return;
  if (t) window.localStorage.setItem(TOKEN_KEY, t);
  else window.localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}

async function req(path: string, opts: RequestInit = {}): Promise<any> {
  const token = getToken();
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string> || {}) };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (!(opts.body instanceof FormData) && opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  const res = await fetch(`${API_URL}${API_PREFIX}${path}`, { ...opts, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try { const j = await res.json(); detail = j.detail || JSON.stringify(j); } catch {}
    throw new ApiError(res.status, typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  if (res.status === 204) return null;
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return res;
}

export const api = {
  // auth
  register: (body: any) => req("/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body: any) => req("/auth/login", { method: "POST", body: JSON.stringify(body) }),
  me: () => req("/auth/me"),
  roles: () => req("/auth/roles"),
  forgotPassword: (email: string) => req("/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) }),
  resetPassword: (token: string, new_password: string) => req("/auth/reset-password", { method: "POST", body: JSON.stringify({ token, new_password }) }),
  // patients
  myProfile: () => req("/patients/me"),
  updateProfile: (body: any) => req("/patients/me", { method: "PUT", body: JSON.stringify(body) }),
  myIdentity: () => req("/patients/me/identity"),
  myQr: () => req("/patients/me/qr"),
  myQrPngUrl: () => `${API_URL}${API_PREFIX}/patients/me/qr.png?token=${getToken()}`,
  regenerateQr: () => req("/patients/me/qr/regenerate", { method: "POST" }),
  revokeQr: (id: string) => req(`/patients/me/qr/${id}/revoke`, { method: "POST" }),
  // memory
  timeline: (params: any = {}) => req(`/timeline${qs(params)}`),
  createEvent: (body: any, patient_id?: string) => req(`/events${patient_id ? `?patient_id=${patient_id}` : ""}`, { method: "POST", body: JSON.stringify(body) }),
  updateEvent: (id: string, body: any) => req(`/events/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteEvent: (id: string) => req(`/events/${id}`, { method: "DELETE" }),
  conditions: (patient_id?: string) => req(`/conditions${patient_id ? `?patient_id=${patient_id}` : ""}`),
  addCondition: (body: any, patient_id?: string) => req(`/conditions${patient_id ? `?patient_id=${patient_id}` : ""}`, { method: "POST", body: JSON.stringify(body) }),
  allergies: (patient_id?: string) => req(`/allergies${patient_id ? `?patient_id=${patient_id}` : ""}`),
  addAllergy: (body: any, patient_id?: string) => req(`/allergies${patient_id ? `?patient_id=${patient_id}` : ""}`, { method: "POST", body: JSON.stringify(body) }),
  medications: (patient_id?: string) => req(`/medications${patient_id ? `?patient_id=${patient_id}` : ""}`),
  addMedication: (body: any, patient_id?: string) => req(`/medications${patient_id ? `?patient_id=${patient_id}` : ""}`, { method: "POST", body: JSON.stringify(body) }),
  prescriptions: (patient_id?: string) => req(`/prescriptions${patient_id ? `?patient_id=${patient_id}` : ""}`),
  addPrescription: (body: any, patient_id?: string) => req(`/prescriptions${patient_id ? `?patient_id=${patient_id}` : ""}`, { method: "POST", body: JSON.stringify(body) }),
  labResults: (patient_id?: string, test?: string) => req(`/lab-results${qs({ patient_id, test_name: test })}`),
  addLab: (body: any, patient_id?: string) => req(`/lab-results${patient_id ? `?patient_id=${patient_id}` : ""}`, { method: "POST", body: JSON.stringify(body) }),
  labHistory: (test: string, patient_id?: string) => req(`/lab-history/${encodeURIComponent(test)}${patient_id ? `?patient_id=${patient_id}` : ""}`),
  episodes: (patient_id?: string) => req(`/episodes${patient_id ? `?patient_id=${patient_id}` : ""}`),
  appointments: (patient_id?: string) => req(`/appointments${patient_id ? `?patient_id=${patient_id}` : ""}`),
  addAppointment: (body: any, patient_id?: string) => req(`/appointments${patient_id ? `?patient_id=${patient_id}` : ""}`, { method: "POST", body: JSON.stringify(body) }),
  graph: (patient_id?: string) => req(`/graph${patient_id ? `?patient_id=${patient_id}` : ""}`),
  // documents
  documents: (patient_id?: string) => req(`/documents${patient_id ? `?patient_id=${patient_id}` : ""}`),
  uploadDocument: (form: FormData) => req("/documents", { method: "POST", body: form }),
  documentFacts: (id: string) => req(`/documents/${id}/facts`),
  reviewFact: (docId: string, factId: string, body: any) => req(`/documents/${docId}/facts/${factId}/review`, { method: "POST", body: JSON.stringify(body) }),
  verifyDocument: (id: string) => req(`/documents/${id}/verify`, { method: "POST" }),
  deleteDocument: (id: string) => req(`/documents/${id}`, { method: "DELETE" }),
  reprocessDocument: (id: string) => req(`/documents/${id}/reprocess`, { method: "POST" }),
  allowedTypes: () => req("/documents/allowed-types"),
  // integrations
  integrationStatus: () => req("/integrations/status"),
  importEmail: (form: FormData) => req("/integrations/email/import", { method: "POST", body: form }),
  importHospitalPortal: (form: FormData) => req("/integrations/hospital-portal/import", { method: "POST", body: form }),
  labImport: (patient_code: string) => req(`/integrations/lab/import${qs({ patient_code })}`, { method: "POST" }),
  abdmDiscover: (abha_id: string) => req(`/integrations/abdm/discover${qs({ abha_id })}`),
  abdmFetch: (consent_id: string) => req(`/integrations/abdm/fetch${qs({ consent_id })}`, { method: "POST" }),
  provenance: (patient_id?: string) => req(`/integrations/provenance${patient_id ? `?patient_id=${patient_id}` : ""}`),
  // consent
  listConsent: () => req("/consent"),
  consentScopes: () => req("/consent/scopes"),
  grantConsent: (body: any) => req("/consent", { method: "POST", body: JSON.stringify(body) }),
  revokeConsent: (id: string) => req(`/consent/${id}/revoke`, { method: "POST" }),
  makeSharingLink: (body: any) => req("/consent/sharing-link", { method: "POST", body: JSON.stringify(body) }),
  // family / caregiver
  family: () => req("/family"),
  inviteFamily: (body: any) => req("/family/invite", { method: "POST", body: JSON.stringify(body) }),
  revokeFamily: (id: string) => req(`/family/${id}/revoke`, { method: "POST" }),
  familyPatients: () => req("/family/patients"),
  familyInvitations: () => req("/family/invitations"),
  acceptFamily: (id: string) => req(`/family/${id}/accept`, { method: "POST" }),
  caregivers: () => req("/caregivers"),
  inviteCaregiver: (body: any) => req("/caregivers/invite", { method: "POST", body: JSON.stringify(body) }),
  revokeCaregiver: (id: string) => req(`/caregivers/${id}/revoke`, { method: "POST" }),
  caregiverPatients: () => req("/caregiver/patients"),
  caregiverInvitations: () => req("/caregiver/invitations"),
  acceptCaregiver: (id: string) => req(`/caregivers/${id}/accept`, { method: "POST" }),
  // emergency
  emergencyResolve: (token: string) => req(`/emergency/resolve${qs({ token })}`),
  emergencyPublicSnapshot: (token: string) => req(`/emergency/public-snapshot${qs({ token })}`),
  emergencyPublicSnapshotStatus: () => req("/emergency/public-snapshot/status"),
  emergencySetPublicSnapshot: (enabled: boolean) => req("/emergency/public-snapshot", { method: "POST", body: JSON.stringify({ enabled }) }),
  emergencyLookup: (q: string, dob: string = "") => req(`/emergency/lookup${qs(dob ? { q, dob } : { q })}`),
  emergencyCardUrl: () => `${API_URL}${API_PREFIX}/emergency/card`,
  emergencyRequestAccess: (body: any) => req("/emergency/request-access", { method: "POST", body: JSON.stringify(body) }),
  emergencyBreakGlass: (body: any) => req("/emergency/break-glass", { method: "POST", body: JSON.stringify(body) }),
  emergencyPinSet: (pin: string) => req("/emergency/pin", { method: "POST", body: JSON.stringify({ pin }) }),
  emergencyPinRemove: () => req("/emergency/pin", { method: "DELETE" }),
  emergencyPinStatus: () => req("/emergency/pin/status"),
  emergencyProfile: (session_token: string) => req(`/emergency/profile${qs({ session_token })}`),
  emergencyRevoke: (session_id: string) => req(`/emergency/revoke${qs({ session_id })}`, { method: "POST" }),
  emergencySessions: () => req("/emergency/sessions"),
  emergencyPreview: () => req("/emergency/profile/preview"),
  // consultations
  languages: () => req("/consultations/languages"),
  providerStatus: () => req("/consultations/provider-status"),
  consultationWarmup: () => req("/consultations/warmup", { method: "POST" }),
  translate: (text: string, source_language: string, target_language: string) => req(`/consultations/translate${qs({ text, source_language, target_language })}`, { method: "POST" }),
  transcribe: (form: FormData) => req("/consultations/transcribe", { method: "POST", body: form }),
  startConsultation: (body: any) => req("/consultations", { method: "POST", body: JSON.stringify(body) }),
  addTurn: (id: string, body: any) => req(`/consultations/${id}/turns`, { method: "POST", body: JSON.stringify(body) }),
  consultation: (id: string) => req(`/consultations/${id}`),
  consultationSummary: (id: string) => req(`/consultations/${id}/summary`, { method: "POST" }),
  confirmSummary: (id: string, body: any) => req(`/consultations/summaries/${id}/confirm`, { method: "POST", body: JSON.stringify(body) }),
  endConsultation: (id: string) => req(`/consultations/${id}/end`, { method: "POST" }),
  // AI
  aiStatus: () => req("/ai/status"),
  aiChat: (question: string, conversation_id?: string, patient_id?: string) => req(`/ai/chat${patient_id ? `?patient_id=${patient_id}` : ""}`, { method: "POST", body: JSON.stringify({ question, conversation_id }) }),
  // system
  capabilities: () => req("/system/capabilities"),
  version: () => req("/system/version"),
  aiConversations: () => req("/ai/conversations"),
  // briefs
  createBrief: (patient_id?: string) => req(`/briefs${patient_id ? `?patient_id=${patient_id}` : ""}`, { method: "POST" }),
  briefPrep: (body: { appointment_title?: string; questions?: string[] }) =>
    req("/briefs/prep", { method: "POST", body: JSON.stringify(body) }),
  listBriefs: () => req("/briefs"),
  setShareSelection: (id: string, share_selection: string[]) => req(`/briefs/${id}/share-selection`, { method: "PUT", body: JSON.stringify({ share_selection }) }),
  briefPdfUrl: (id: string) => `${API_URL}${API_PREFIX}/briefs/${id}/pdf`,
  // conflicts
  conflicts: (status?: string, patient_id?: string) => req(`/conflicts${qs({ status, patient_id })}`),
  conflictSources: (id: string) => req(`/conflicts/${id}/sources`),
  resolveConflict: (id: string, body: any) => req(`/conflicts/${id}/resolve`, { method: "POST", body: JSON.stringify(body) }),
  // analytics
  completeness: (patient_id?: string) => req(`/completeness${patient_id ? `?patient_id=${patient_id}` : ""}`),
  // audit + notifications
  audit: () => req("/audit"),
  accessHistory: () => req("/audit/access"),
  notifications: () => req("/notifications"),
  markRead: (id: string) => req(`/notifications/${id}/read`, { method: "POST" }),
  markAllRead: () => req("/notifications/read-all", { method: "POST" }),
  // export
  exportJson: () => req("/export/json"),
  exportCsvUrl: () => `${API_URL}${API_PREFIX}/export/csv`,
  exportFhir: () => req("/export/fhir"),
  exportPdfUrl: () => `${API_URL}${API_PREFIX}/export/pdf`,
  requestDeletion: () => req("/export/deletion-request", { method: "POST" }),
  // doctor
  doctorMe: () => req("/doctor/me"),
  updateDoctorMe: (body: any) => req("/doctor/me", { method: "PUT", body: JSON.stringify(body) }),
  authorisedPatients: () => req("/doctor/patients"),
  addNote: (pid: string, body: any) => req(`/doctor/patients/${pid}/notes`, { method: "POST", body: JSON.stringify(body) }),
  doctorShareSummary: (pid: string, body: any) => req(`/doctor/patients/${pid}/share-summary`, { method: "POST", body: JSON.stringify(body) }),
  // admin
  adminUsers: () => req("/admin/users"),
  adminSetActive: (id: string, active: boolean) => req(`/admin/users/${id}/active${qs({ active })}`, { method: "POST" }),
  adminHealth: () => req("/admin/system-health"),
  adminSecurityEvents: () => req("/admin/security-events"),
  adminConfig: () => req("/admin/config"),
};

function qs(params: Record<string, any>): string {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "");
  if (!entries.length) return "";
  return "?" + entries.map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`).join("&");
}

export async function downloadWithAuth(url: string, filename: string) {
  const token = getToken();
  const res = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new ApiError(res.status, "Download failed");
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl; a.download = filename; document.body.appendChild(a); a.click(); a.remove();
  URL.revokeObjectURL(objUrl);
}

