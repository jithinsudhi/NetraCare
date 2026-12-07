"use client";

import { useCallback, useEffect, useState } from "react";
import { api, type Appointment } from "@/lib/api";
import { errText, todayISO, type Notice } from "@/lib/utils";
import { ApptTable } from "@/components/ApptTable";
import { Banner } from "@/components/Banner";
import { PatientSummary } from "@/components/PatientSummary";
import { MonthCalendar, monthLabel } from "@/components/MonthCalendar";

export function DoctorPanel() {
  const [month, setMonth] = useState(() => todayISO().slice(0, 7)); // current month by default
  const [date, setDate] = useState(""); // empty = the whole month
  const [all, setAll] = useState<Appointment[]>([]); // the API returns only this doctor's appointments
  const [notice, setNotice] = useState<Notice>(null);

  const refresh = useCallback(
    () => api.appointments().then(setAll).catch((e) => setNotice({ kind: "error", text: errText(e) })),
    [],
  );
  useEffect(() => { refresh(); }, [refresh]);

  const rows = all.filter((a) => (date ? a.date === date : a.date.startsWith(month)));

  const [completing, setCompleting] = useState<Appointment | null>(null);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [opened, setOpened] = useState<Appointment | null>(null);

  function pickDay(day: string) {
    setDate(day); setCompleting(null); setOpened(null);
    refresh();
  }

  function pickMonth(next: string) {
    setMonth(next); setDate(""); setCompleting(null); setOpened(null);
    refresh();
  }

  function startComplete(a: Appointment) {
    setCompleting(a); setNote(""); setNotice(null);
  }

  async function complete(a: Appointment) {
    setSaving(true);
    try {
      await api.complete(a.id, note);
      setNotice({ kind: "ok", text: `Marked ${a.patient_name}'s visit as completed.` });
      setCompleting(null);
      setOpened(null); // reopen to see the new note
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
        <MonthCalendar
          month={month} selected={date} today={todayISO()} appointments={all}
          onMonth={pickMonth} onSelect={pickDay}
        />
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-sm text-muted">{date ? `Showing ${date}` : `Showing all of ${monthLabel(month)}`}</p>
          {date && <button className="btn py-1" onClick={() => pickDay("")}>Show whole month</button>}
        </div>
        <ApptTable
          rows={rows} showPatient onComplete={startComplete} onOpenPatient={setOpened}
          emptyText={date ? "No appointments on this day." : "No appointments for this month yet."}
        />
        {opened && <PatientSummary key={opened.id} appointment={opened} onClose={() => setOpened(null)} />}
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
