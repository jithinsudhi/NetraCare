"use client";

import { useCallback, useEffect, useState } from "react";
import { api, type Appointment } from "@/lib/api";
import { errText, todayISO, type Notice } from "@/lib/utils";
import { ApptTable } from "@/components/ApptTable";
import { Banner } from "@/components/Banner";

export function DoctorPanel() {
  const [date, setDate] = useState(todayISO);
  const [rows, setRows] = useState<Appointment[]>([]);
  const [notice, setNotice] = useState<Notice>(null);

  const refresh = useCallback(
    () => api.appointments({ date }).then(setRows).catch((e) => setNotice({ kind: "error", text: errText(e) })),
    [date],
  );
  useEffect(() => { refresh(); }, [refresh]);

  const [completing, setCompleting] = useState<Appointment | null>(null);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);

  function startComplete(a: Appointment) {
    setCompleting(a); setNote(""); setNotice(null);
  }

  async function complete(a: Appointment) {
    setSaving(true);
    try {
      await api.complete(a.id, note);
      setNotice({ kind: "ok", text: `Marked ${a.patient_name}'s visit as completed.` });
      setCompleting(null);
    } catch (e) {
      setNotice({ kind: "error", text: errText(e) }); // keep the box open so the note is not lost
    }
    setSaving(false);
    refresh();
  }

  return (
    <div className="grid gap-6">
      <Banner notice={notice} />
      <section className="grid gap-3">
        <h2 className="text-xl font-semibold">My schedule</h2>
        <label className="field w-fit">Day
          <input className="input" type="date" value={date} onChange={(e) => { setDate(e.target.value); setCompleting(null); }} />
        </label>
        <ApptTable rows={rows} showPatient onComplete={startComplete} />
        {completing && (
          <div className="card">
            <h3 className="text-lg font-semibold">
              Complete visit: {completing.patient_name}, {completing.date} at {completing.start_time}
            </h3>
            <label className="field">Doctor&apos;s note (required)
              <textarea className="input" rows={4} autoFocus value={note} onChange={(e) => setNote(e.target.value)} />
            </label>
            <div className="flex gap-2">
              <button className="btn btn-primary" disabled={saving} onClick={() => complete(completing)}>Save and complete</button>
              <button className="btn" disabled={saving} onClick={() => setCompleting(null)}>Close</button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
