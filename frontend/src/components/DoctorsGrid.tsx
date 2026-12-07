"use client";

import { useEffect, useState } from "react";
import { api, type Doctor } from "@/lib/api";
import { errText } from "@/lib/utils";

/** Live list of doctors from the backend. */
export function DoctorsGrid() {
  const [doctors, setDoctors] = useState<Doctor[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.doctors().then(setDoctors).catch((e) => setError(errText(e)));
  }, []);

  if (error) return <p className="text-sm text-muted">Doctor list unavailable right now. {error}</p>;
  if (!doctors) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true">
        {Array.from({ length: 3 }, (_, i) => <div key={i} className="card h-28 animate-pulse" />)}
      </div>
    );
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {doctors.map((d) => (
        <div key={d.id} className="card content-start gap-3">
          <div className="flex items-center gap-3">
            <span className="grid h-11 w-11 place-items-center rounded-full bg-accent-soft font-semibold text-accent">
              {d.name.replace(/^Dr\.?\s*/, "").split(" ").map((p) => p[0]).join("").slice(0, 2)}
            </span>
            <strong>{d.name}</strong>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {d.specialities.map((s) => (
              <span key={s} className="rounded-full border border-line px-2.5 py-0.5 text-xs text-muted">{s}</span>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
