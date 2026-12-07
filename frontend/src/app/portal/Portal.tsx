"use client";

import Link from "next/link";
import { useSession } from "@/components/SessionProvider";
import { PatientPanel } from "@/components/portal/PatientPanel";
import { StaffPanel } from "@/components/portal/StaffPanel";
import { DoctorPanel } from "@/components/portal/DoctorPanel";

const titles = { patient: "Patient portal", staff: "Front desk", doctor: "Doctor's desk" };

export function Portal() {
  const { session } = useSession();

  if (!session) {
    return (
      <div className="card mx-auto max-w-md gap-3 text-center">
        <h1 className="text-2xl font-bold">Please log in</h1>
        <p className="text-sm text-muted">Log in as a patient, staff member or doctor to see your portal.</p>
        <Link href="/login" className="btn btn-primary mx-auto w-fit">Go to log in</Link>
      </div>
    );
  }

  return (
    <div className="grid gap-6">
      <div className="grid gap-1">
        <h1 className="text-3xl font-bold tracking-tight">{titles[session.role]}</h1>
        <p className="text-sm text-muted">Welcome, {session.name}.</p>
      </div>
      {session.role === "patient" && <PatientPanel session={session} />}
      {session.role === "staff" && <StaffPanel />}
      {session.role === "doctor" && <DoctorPanel />}
    </div>
  );
}
