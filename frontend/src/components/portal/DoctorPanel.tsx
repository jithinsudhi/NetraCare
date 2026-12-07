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

  async function complete(a: Appointment) {
    try {
      await api.complete(a.id);
      setNotice({ kind: "ok", text: `Marked ${a.patient_name}'s visit as completed.` });
    } catch (e) {
      setNotice({ kind: "error", text: errText(e) });
    }
    refresh();
  }

  return (
    <div className="grid gap-6">
      <Banner notice={notice} />
      <section className="grid gap-3">
        <h2 className="text-xl font-semibold">My schedule</h2>
        <label className="field w-fit">Day
          <input className="input" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </label>
        <ApptTable rows={rows} showPatient onComplete={complete} />
      </section>
    </div>
  );
}
