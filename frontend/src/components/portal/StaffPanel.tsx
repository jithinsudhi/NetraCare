"use client";

import { useCallback, useEffect, useState } from "react";
import { api, type Appointment, type Approval, type Doctor, type PatientRow, type UrgentCase } from "@/lib/api";
import { UrgentList } from "@/components/UrgentList";
import { errText, kindOf, type Notice } from "@/lib/utils";
import { ApptTable } from "@/components/ApptTable";
import { ApprovalList } from "@/components/ApprovalList";
import { Banner } from "@/components/Banner";
import { BookingForm } from "@/components/BookingForm";
import { SearchDebug } from "@/components/SearchDebug";

export function StaffPanel() {
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [patients, setPatients] = useState<PatientRow[]>([]);
  const [rows, setRows] = useState<Appointment[]>([]);
  const [fDate, setFDate] = useState("");
  const [fDoctor, setFDoctor] = useState("");
  const [forWhom, setForWhom] = useState(""); // patient id, or "walkin"
  const [mobile, setMobile] = useState("");
  const [name, setName] = useState("");
  const [notice, setNotice] = useState<Notice>(null);

  const showError = (e: unknown) => setNotice({ kind: "error", text: errText(e) });
  const refresh = useCallback(
    () => api.appointments({ date: fDate, doctor_id: fDoctor }).then(setRows).catch(showError),
    [fDate, fDoctor],
  );
  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    api.doctors().then(setDoctors).catch(showError);
    api.patients().then(setPatients).catch(showError);
  }, []);

  const [urgent, setUrgent] = useState<UrgentCase[]>([]);
  const refreshUrgent = useCallback(() => api.urgentCases().then(setUrgent).catch(showError), []);
  useEffect(() => {
    refreshUrgent();
    const timer = setInterval(refreshUrgent, 30000); // patients can raise cases at any time
    return () => clearInterval(timer);
  }, [refreshUrgent]);

  const [approvals, setApprovals] = useState<Approval[]>([]);
  const refreshApprovals = useCallback(() => api.approvals().then(setApprovals).catch(showError), []);
  useEffect(() => {
    refreshApprovals();
    const timer = setInterval(refreshApprovals, 30000);
    return () => clearInterval(timer);
  }, [refreshApprovals]);

  async function decide(r: Approval, approve: boolean) {
    try {
      await api.decide(r.id, approve);
      setNotice({ kind: "ok", text: `${approve ? "Approved" : "Rejected"} ${r.patient_name}'s ${r.action} request.` });
    } catch (e) {
      showError(e);
    }
    refreshApprovals();
    refresh();
  }

  async function markSeen(c: UrgentCase) {
    try {
      await api.markSeen(c.id);
    } catch (e) {
      showError(e);
    }
    refreshUrgent();
  }

  async function cancel(a: Appointment) {
    try {
      await api.cancel(a.id);
      setNotice({ kind: "ok", text: `Cancelled ${a.patient_name}'s appointment.` });
    } catch (e) {
      setNotice({ kind: kindOf(e), text: errText(e) });
    }
    refresh();
    refreshApprovals(); // a direct cancel clears that appointment's request
  }

  const walkIn = forWhom === "walkin";
  const who: Record<string, string> | undefined = walkIn ? { mobile, name } : forWhom ? { patient_id: forWhom } : undefined;
  const ready = walkIn ? /^\d{10}$/.test(mobile) && name.trim() !== "" : forWhom !== "";

  return (
    <div className="grid gap-6">
      <UrgentList cases={urgent} onSeen={markSeen} />
      <ApprovalList requests={approvals} onDecide={decide} />
      <Banner notice={notice} />
      <section className="card">
        <h3 className="text-lg font-semibold">Book for a patient</h3>
        <div className="flex flex-wrap items-end gap-3">
          <label className="field">Patient
            <select className="input" value={forWhom} onChange={(e) => setForWhom(e.target.value)}>
              <option value="">Choose…</option>
              <option value="walkin">Walk-in (new or existing by mobile)</option>
              {patients.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.mobile})</option>)}
            </select>
          </label>
          {walkIn && (
            <>
              <label className="field">Mobile
                <input className="input" value={mobile} onChange={(e) => setMobile(e.target.value)} maxLength={10} inputMode="numeric" />
              </label>
              <label className="field">Name
                <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
              </label>
            </>
          )}
        </div>
      </section>
      <BookingForm
        doctors={doctors} who={who} ready={ready}
        onResult={(n, booked) => {
          setNotice(n);
          refreshUrgent(); // a refused booking can still raise an urgent case
          if (booked) { refresh(); api.patients().then(setPatients).catch(showError); }
        }}
      />
      <section className="grid gap-3">
        <h2 className="text-xl font-semibold">All appointments</h2>
        <div className="flex flex-wrap items-end gap-3">
          <label className="field">Day
            <input className="input" type="date" value={fDate} onChange={(e) => setFDate(e.target.value)} />
          </label>
          <label className="field">Doctor
            <select className="input" value={fDoctor} onChange={(e) => setFDoctor(e.target.value)}>
              <option value="">All doctors</option>
              {doctors.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </label>
          <button className="btn" onClick={() => { setFDate(""); setFDoctor(""); }}>Clear filters</button>
        </div>
        <ApptTable rows={rows} showPatient showDoctor showVia onCancel={cancel} />
      </section>
      <SearchDebug />
    </div>
  );
}
