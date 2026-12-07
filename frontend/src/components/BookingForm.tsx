"use client";

import { useEffect, useState } from "react";
import { api, ApiError, type Doctor } from "@/lib/api";
import { errText, kindOf, todayISO, type Notice } from "@/lib/utils";

/** Pick doctor, speciality, type and date, see free slots, click one to book. Used by Patient and Staff. */
export function BookingForm({
  doctors, who, ready, onResult,
}: {
  doctors: Doctor[];
  /** Extra fields identifying the patient (staff only). `ready` = enough info to book. */
  who?: Record<string, string>; ready: boolean;
  onResult: (n: Notice, booked: boolean) => void;
}) {
  const [doctorId, setDoctorId] = useState("");
  const [speciality, setSpeciality] = useState("");
  const [visitType, setVisitType] = useState("new");
  const [date, setDate] = useState(todayISO);
  const [slots, setSlots] = useState<string[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [tick, setTick] = useState(0);
  const [reason, setReason] = useState("");
  const [booking, setBooking] = useState(false);
  const hasReason = reason.trim() !== "";
  // Staff switching patient must not carry one patient's reason over to another.
  const patientKey = who?.patient_id ?? (who ? "walk-in" : "");
  const [reasonFor, setReasonFor] = useState(patientKey);
  if (reasonFor !== patientKey) { setReasonFor(patientKey); setReason(""); }

  const doctor = doctors.find((d) => d.id === doctorId);
  const patientIdForSlots = who?.patient_id;
  const canQuery = Boolean(doctorId && speciality && date);

  useEffect(() => {
    if (!canQuery) return;
    let live = true;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- reset before fetching new slots
    setLoading(true); setSlots([]); setMessage(null);
    api.slots({ doctor_id: doctorId, date, speciality, visit_type: visitType, patient_id: patientIdForSlots })
      .then((r) => { if (live) { setSlots(r.slots); setMessage(r.message); } })
      .catch((e) => { if (live) setMessage(errText(e)); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [canQuery, doctorId, speciality, visitType, date, patientIdForSlots, tick]);

  async function book(time: string) {
    setBooking(true);
    try {
      const a = await api.book({ doctor_id: doctorId, speciality, visit_type: visitType, date, start_time: time, reason, ...who });
      setReason("");
      onResult({ kind: "ok", text: `Booked ${a.speciality} with ${a.doctor_name} on ${a.date} at ${a.start_time} for ${a.patient_name}.`, emergency: a.emergency_message }, true);
    } catch (e) {
      onResult({ kind: kindOf(e), text: errText(e), emergency: e instanceof ApiError ? e.emergency : null }, false);
    }
    setBooking(false);
    setTick((t) => t + 1); // refresh slots either way
  }


  const shownSlots = canQuery ? slots : [];
  const shownMessage = canQuery ? message : null;

  return (
    <div className="card">
      <h3 className="text-lg font-semibold">Book an appointment</h3>
      <div className="flex flex-wrap items-end gap-3">
        <label className="field">Doctor
          <select className="input" value={doctorId} onChange={(e) => { setDoctorId(e.target.value); setSpeciality(""); }}>
            <option value="">Choose…</option>
            {doctors.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </label>
        <label className="field">Speciality
          <select className="input" value={speciality} onChange={(e) => setSpeciality(e.target.value)} disabled={!doctor}>
            <option value="">Choose…</option>
            {doctor?.specialities.map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
        <label className="field">Visit type
          <select className="input" value={visitType} onChange={(e) => setVisitType(e.target.value)}>
            <option value="new">New consultation (20 min)</option>
            <option value="follow_up">Follow-up (10 min)</option>
          </select>
        </label>
        <label className="field">Date
          <input className="input" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </label>
      </div>
      <label className="field">What is the reason for your visit?
        <textarea className="input" rows={2} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
        <span className="text-xs tabular-nums">{reason.length}/300</span>
      </label>
      {!ready && <p className="text-sm text-muted">Choose who this booking is for first.</p>}
      {shownSlots.length > 0 && !hasReason && <p className="text-sm text-muted">Enter the reason for the visit to pick a time.</p>}
      {booking && <p className="text-sm text-muted">Checking your reason and booking…</p>}
      {canQuery && loading && <p className="text-sm text-muted">Loading slots…</p>}
      {shownMessage && <p className="text-sm text-muted">{shownMessage}</p>}
      {shownSlots.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {shownSlots.map((s) => (
            <button
              key={s}
              className="rounded-lg bg-accent-soft px-3 py-1.5 text-sm font-medium tabular-nums text-accent transition hover:ring-2 hover:ring-accent/40 disabled:cursor-not-allowed disabled:opacity-50"
              disabled={!ready || !hasReason || booking}
              onClick={() => book(s)}
            >
              {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
