"use client";

import { useEffect, useState } from "react";
import { api, type Appointment, type Summary } from "@/lib/api";
import { errText } from "@/lib/utils";

/** AI summary plus the recorded notes. Give it key={appointment.id} so each patient starts fresh. */
export function PatientSummary({ appointment, onClose }: { appointment: Appointment; onClose: () => void }) {
  const [data, setData] = useState<Summary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    api.summary(appointment.patient_id, appointment.id)
      .then((s) => { if (live) setData(s); })
      .catch((e) => { if (live) setError(errText(e)); });
    return () => { live = false; };
  }, [appointment.patient_id, appointment.id]);

  return (
    <div className="card" aria-live="polite">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-lg font-semibold">{appointment.patient_name}</h3>
        <button className="btn py-1" onClick={onClose}>Close</button>
      </div>
      {error && <p className="text-sm text-danger">{error}</p>}
      {!data && !error && <p className="text-sm text-muted">Writing summary…</p>}
      {data && (
        <>
          <div className="grid gap-1 rounded-lg bg-accent-soft p-3">
            {data.available && <p className="text-xs font-semibold text-muted">AI summary of recorded notes. Check the notes below.</p>}
            <p>{data.summary}</p>
          </div>
          <h4 className="font-semibold">Past notes</h4>
          {data.visits.length === 0 && <p className="text-sm text-muted">No previous visits on record.</p>}
          <ul className="grid gap-2">
            {data.visits.map((v, i) => (
              <li key={i} className="rounded-lg border border-line p-3 text-sm">
                <p className="font-medium">{v.date} · {v.doctor_name} · {v.speciality}</p>
                {v.reason && <p className="text-muted">Reason: {v.reason}</p>}
                <p className="break-words">{v.note ?? "No note recorded."}</p>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
