import { ApiError } from "./api";

export type Notice = { kind: "ok" | "error" | "info"; text: string; emergency?: string | null } | null;

export const errText = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong.");

/** A patient cancel inside the 2-hour window is routed to staff: show it as info, not an error. */
export const kindOf = (e: unknown): "error" | "info" =>
  e instanceof ApiError && e.outcome === "to_staff" ? "info" : "error";

export const todayISO = () => {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};
