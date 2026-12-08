import type { Approval } from "@/lib/api";

/** Patients' cancels and reschedules inside 2 hours, waiting for Staff. */
export function ApprovalList({ requests, onDecide }: { requests: Approval[]; onDecide: (r: Approval, approve: boolean) => void }) {
  if (requests.length === 0) return null;
  return (
    <section className="grid gap-3 rounded-xl border-2 border-line bg-info-soft p-4">
      <h2 className="text-xl font-semibold text-info">Waiting for approval ({requests.length})</h2>
      {requests.map((r) => (
        <div key={r.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface p-3 text-sm">
          <div className="grid min-w-0 gap-1">
            <p className="font-semibold">{r.patient_name}: {r.action} request</p>
            <p>{r.speciality} with {r.doctor_name}, {r.date} {r.start_time} ({r.appointment_id})</p>
            {r.action === "reschedule" && <p>Move to {r.new_doctor_name}, {r.new_date} {r.new_start}</p>}
          </div>
          <div className="flex gap-2">
            <button className="btn btn-primary py-1" onClick={() => onDecide(r, true)}>Approve</button>
            <button className="btn py-1" onClick={() => onDecide(r, false)}>Reject</button>
          </div>
        </div>
      ))}
    </section>
  );
}
