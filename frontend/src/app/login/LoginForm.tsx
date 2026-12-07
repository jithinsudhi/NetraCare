"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { api, type Doctor, type Role } from "@/lib/api";
import { errText, type Notice } from "@/lib/utils";
import { Banner } from "@/components/Banner";
import { useSession } from "@/components/SessionProvider";

const roles: Role[] = ["patient", "staff", "doctor"];

export function LoginForm() {
  const router = useRouter();
  const { session, login } = useSession();
  const [role, setRole] = useState<Role>("patient");
  const [mobile, setMobile] = useState("");
  const [name, setName] = useState("");
  const [doctorId, setDoctorId] = useState("");
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [notice, setNotice] = useState<Notice>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.doctors().then(setDoctors).catch((e) => setNotice({ kind: "error", text: errText(e) }));
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    setBusy(true);
    try {
      login(await api.login({ role, mobile, name, doctor_id: doctorId }));
      router.push("/portal");
    } catch (err) {
      setNotice({ kind: "error", text: errText(err) });
    } finally {
      setBusy(false);
    }
  }

  if (session) {
    return (
      <div className="card gap-3">
        <p>You are signed in as <strong>{session.name}</strong> ({session.role}).</p>
        <Link href="/portal" className="btn btn-primary w-fit">Go to my portal</Link>
      </div>
    );
  }

  return (
    <div className="grid gap-4">
      <div className="grid grid-cols-3 gap-1 rounded-xl border border-line bg-surface p-1" role="tablist" aria-label="Log in as">
        {roles.map((r) => (
          <button
            key={r}
            type="button"
            role="tab"
            aria-selected={r === role}
            className={`rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              r === role ? "bg-accent text-white dark:text-bg" : "text-muted hover:text-ink"
            }`}
            onClick={() => { setRole(r); setNotice(null); }}
          >
            {r[0].toUpperCase() + r.slice(1)}
          </button>
        ))}
      </div>
      <form className="card gap-4" onSubmit={submit}>
        {role === "patient" && (
          <>
            <label className="field">Mobile number
              <input className="input w-full" value={mobile} onChange={(e) => setMobile(e.target.value)} inputMode="numeric" maxLength={10} placeholder="9000000001" autoComplete="tel" />
            </label>
            <label className="field">Name
              <input className="input w-full" value={name} onChange={(e) => setName(e.target.value)} placeholder="Asha Verma" autoComplete="name" />
            </label>
            <p className="text-sm text-muted">New mobile number? Entering it creates your patient record.</p>
          </>
        )}
        {role === "staff" && (
          <label className="field">Your name
            <input className="input w-full" value={name} onChange={(e) => setName(e.target.value)} />
          </label>
        )}
        {role === "doctor" && (
          <label className="field">Doctor
            <select className="input w-full" value={doctorId} onChange={(e) => setDoctorId(e.target.value)}>
              <option value="">Choose…</option>
              {doctors.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </label>
        )}
        <Banner notice={notice} />
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
      </form>
    </div>
  );
}
