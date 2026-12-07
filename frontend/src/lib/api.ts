const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export type Role = "patient" | "staff" | "doctor";
export interface Session { token: string; role: Role; name: string; patient_id?: string; doctor_id?: string }
export interface Doctor { id: string; name: string; specialities: string[] }
export interface PatientRow { id: string; name: string; mobile: string }
export interface Appointment {
  id: string; patient_id: string; patient_name: string; doctor_id: string; doctor_name: string;
  speciality: string; visit_type: string; date: string; start_time: string; end_time: string; status: string;
  reason: string | null; urgent: boolean;
}
export interface SlotsResult { slots: string[]; message: string | null }

/** A refusal or error from the backend, with a message safe to show to the user. */
export class ApiError extends Error {
  constructor(message: string, public status: number, public reason?: string, public outcome?: string) {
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
    if (data?.message) throw new ApiError(data.message, res.status, data.reason_code, data.outcome);
    throw new ApiError("Please check the details you entered and try again.", res.status);
  }
  return data as T;
}

const qs = (o: Record<string, string | undefined>) =>
  "?" + new URLSearchParams(Object.entries(o).filter(([, v]) => v) as [string, string][]).toString();

export const api = {
  login: (body: { role: Role; mobile?: string; name?: string; doctor_id?: string }) => call<Session>("POST", "/login", body),
  doctors: () => call<Doctor[]>("GET", "/doctors"),
  patients: () => call<PatientRow[]>("GET", "/patients"),
  slots: (p: { doctor_id: string; date: string; speciality: string; visit_type: string; patient_id?: string }) =>
    call<SlotsResult>("GET", "/slots" + qs(p)),
  book: (body: Record<string, unknown>) => call<Appointment>("POST", "/appointments", body),
  appointments: (p: { date?: string; doctor_id?: string } = {}) => call<Appointment[]>("GET", "/appointments" + qs(p)),
  cancel: (id: string) => call<Appointment>("POST", `/appointments/${id}/cancel`),
  complete: (id: string, note: string) => call<Appointment>("POST", `/appointments/${id}/complete`, { note }),
};
