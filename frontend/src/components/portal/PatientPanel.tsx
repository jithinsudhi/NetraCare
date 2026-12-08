"use client";

import { useCallback, useEffect, useState } from "react";
import { api, type Appointment, type Doctor, type Session } from "@/lib/api";
import { errText, kindOf, type Notice } from "@/lib/utils";
import { ApptTable } from "@/components/ApptTable";
import { Banner } from "@/components/Banner";
import { BookingForm } from "@/components/BookingForm";
import { ChatPanel } from "@/components/ChatPanel";
import { FactCard } from "@/components/FactCard";

export function PatientPanel({ session }: { session: Session }) {
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [mine, setMine] = useState<Appointment[]>([]);
  const [notice, setNotice] = useState<Notice>(null);

  const refresh = useCallback(
    () => api.appointments().then(setMine).catch((e) => setNotice({ kind: "error", text: errText(e) })),
    [],
  );
  useEffect(() => {
    api.doctors().then(setDoctors).catch((e) => setNotice({ kind: "error", text: errText(e) }));
    refresh();
  }, [refresh]);

  async function cancel(a: Appointment) {
    try {
      await api.cancel(a.id);
      setNotice({ kind: "ok", text: "Appointment cancelled." });
    } catch (e) {
      setNotice({ kind: kindOf(e), text: errText(e) });
    }
    refresh();
  }

  return (
    <div className="grid gap-6">
      <Banner notice={notice} />
      <FactCard />
      <ChatPanel onChanged={refresh} />
      <section className="grid gap-3">
        <h2 className="text-xl font-semibold">Our doctors</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {doctors.map((d) => (
            <div className="card gap-1" key={d.id}>
              <strong>{d.name}</strong>
              <span className="text-sm text-muted">{d.specialities.join(", ")}</span>
            </div>
          ))}
        </div>
      </section>
      <div id="book" className="scroll-mt-24">
        <BookingForm doctors={doctors} ready onResult={(n, booked) => { setNotice(n); if (booked) refresh(); }} />
      </div>
      <section className="grid gap-3">
        <h2 className="text-xl font-semibold">My appointments</h2>
        <ApptTable rows={mine} showDoctor onCancel={cancel} />
      </section>
      <p className="text-sm text-muted">
        Signed in as {session.name}. Within 2 hours of an appointment, a cancel or change goes to Staff for approval.
      </p>
    </div>
  );
}
