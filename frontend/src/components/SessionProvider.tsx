"use client";

import { createContext, useContext, useState, type ReactNode } from "react";
import { setToken, type Session } from "@/lib/api";

interface SessionCtx {
  session: Session | null;
  login: (s: Session) => void;
  logout: () => void;
}

const Ctx = createContext<SessionCtx | null>(null);

/** Kept in memory only: a full page reload logs you out (simple by design, same as before). */
export function SessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);

  function login(s: Session) { setToken(s.token); setSession(s); }
  function logout() { setToken(null); setSession(null); }

  return <Ctx.Provider value={{ session, login, logout }}>{children}</Ctx.Provider>;
}

export function useSession() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useSession must be used inside <SessionProvider>");
  return ctx;
}
