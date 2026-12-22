const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export type Role = "patient" | "staff" | "doctor";
export interface Session { token: string; role: Role; name: string; patient_id?: string; doctor_id?: string }
export interface Doctor { id: string; name: string; specialities: string[] }
export interface PatientRow { id: string; name: string; mobile: string }
export interface Appointment {
  id: string; patient_id: string; patient_name: string; doctor_id: string; doctor_name: string;
  speciality: string; visit_type: string; date: string; start_time: string; end_time: string; status: string;
  reason: string | null; urgent: boolean; request: string | null;
  booked_via: "website" | "chat" | "staff" | "mcp"; intake_notes: string | null;
}
export interface SlotsResult { slots: string[]; message: string | null }
export interface Fact { fact: string; caveat: string; fallback: boolean }
export interface Booking extends Appointment { emergency_message: string | null }
export interface UrgentCase {
  id: number; patient_id: string; patient_name: string; mobile: string; appointment_id: string | null;
  reason: string; category: string; why: string; source: "booking" | "chat" | "mcp"; created_at: string;
}
export interface ChatReply {
  type: "reply" | "emergency"; text: string; sources: string[]; skills: string[]; partners: string[]; pending_action: { summary: string } | null;
}
export interface Approval {
  id: number; action: "cancel" | "reschedule"; status: string; appointment_id: string; patient_name: string;
  doctor_name: string; speciality: string; date: string; start_time: string;
  new_doctor_name: string | null; new_date: string | null; new_start: string | null;
}
export interface SearchHit { chunk_id: string; source: string; section: string; score: number }
export interface SearchResult { keyword: SearchHit[]; vector: SearchHit[]; hybrid: SearchHit[]; error: string | null }
export interface Visit { date: string; doctor_name: string; speciality: string; visit_type: string; reason: string | null; note: string | null }
export interface Summary { summary: string; available: boolean; visits: Visit[] }

/** A refusal or error from the backend, with a message safe to show to the user. */
export class ApiError extends Error {
  constructor(
    message: string, public status: number, public reason?: string, public outcome?: string,
    public emergency?: string,
  ) {
    super(message);
  }
}

let token: string | null = null;
export const setToken = (t: string | null) => { token = t; };

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, {
      method,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (data?.message) throw new ApiError(data.message, res.status, data.reason_code, data.outcome, data.emergency_message);
    throw new ApiError("Please check the details you entered and try again.", res.status);
  }
  return data as T;
}

const qs = (o: Record<string, string | undefined>) =>
  "?" + new URLSearchParams(Object.entries(o).filter(([, v]) => v) as [string, string][]).toString();

export const api = {
  login: (body: { role: Role; mobile?: string; name?: string; doctor_id?: string }) => call<Session>("POST", "/login", body),
  doctors: () => call<Doctor[]>("GET", "/doctors"),
  fact: (previous?: string) => call<Fact>("GET", "/fact-of-the-day" + qs({ previous })),
  patients: () => call<PatientRow[]>("GET", "/patients"),
  slots: (p: { doctor_id: string; date: string; speciality: string; visit_type: string; patient_id?: string }) =>
    call<SlotsResult>("GET", "/slots" + qs(p)),
  book: (body: Record<string, unknown>) => call<Booking>("POST", "/appointments", body),
  chat: (body: { thread_id: string; message?: string; confirm?: boolean }) => call<ChatReply>("POST", "/chat", body),
  approvals: () => call<Approval[]>("GET", "/staff/approvals"),
  decide: (id: number, approve: boolean) => call<Approval>("POST", `/staff/approvals/${id}/${approve ? "approve" : "reject"}`),
  searchDebug: (q: string) => call<SearchResult>("GET", "/staff/search-debug" + qs({ q })),
  urgentCases: () => call<UrgentCase[]>("GET", "/urgent-cases"),
  markSeen: (id: number) => call<UrgentCase>("POST", `/urgent-cases/${id}/seen`),
  summary: (patientId: string, appointmentId: string) =>
    call<Summary>("GET", `/doctor/patients/${encodeURIComponent(patientId)}/summary` + qs({ appointment_id: appointmentId })),
  appointments: (p: { date?: string; doctor_id?: string } = {}) => call<Appointment[]>("GET", "/appointments" + qs(p)),
  cancel: (id: string) => call<Appointment>("POST", `/appointments/${id}/cancel`),
  complete: (id: string, note: string) => call<Appointment>("POST", `/appointments/${id}/complete`, { note }),
};
