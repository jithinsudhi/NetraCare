import type { Appointment } from "@/lib/api";

const pill: Record<string, string> = {
  booked: "bg-accent-soft text-accent",
  cancelled: "bg-danger-soft text-danger",
  completed: "bg-ok-soft text-ok",
};

const viaLabel: Record<string, string> = { website: "Website", chat: "Chat", staff: "Staff", mcp: "MCP" };

export function ApptTable({
  rows, showPatient, showDoctor, showVia, onCancel, onComplete, onOpenPatient, emptyText = "No appointments.",
}: {
  rows: Appointment[]; showPatient?: boolean; showDoctor?: boolean; showVia?: boolean; emptyText?: string;
  onOpenPatient?: (a: Appointment) => void;
  onCancel?: (a: Appointment) => void; onComplete?: (a: Appointment) => void;
}) {
  if (rows.length === 0) return <p className="text-sm text-muted">{emptyText}</p>;
  const th = "px-3 py-2.5 text-left text-xs font-semibold uppercase tracking-wide text-muted";
  const td = "whitespace-nowrap px-3 py-2.5";
  return (
    <div className="overflow-x-auto rounded-xl border border-line bg-surface">
      <table className="w-full border-collapse text-sm">
        <thead className="border-b border-line">
          <tr>
            <th className={th}>Date</th><th className={th}>Time</th>
            {showPatient && <th className={th}>Patient</th>}{showDoctor && <th className={th}>Doctor</th>}
            <th className={th}>Speciality</th><th className={th}>Type</th><th className={th}>Reason</th>{showVia && <th className={th}>Booked via</th>}<th className={th}>Status</th>
            <th className={th}><span className="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((a) => (
            <tr key={a.id}>
              <td className={`${td} tabular-nums`}>{a.date}</td>
              <td className={`${td} tabular-nums`}>{a.start_time}–{a.end_time}</td>
              {showPatient && (
                <td className={td}>
                  {onOpenPatient && a.status !== "cancelled"
                    ? <button className="font-medium text-accent underline" onClick={() => onOpenPatient(a)}>{a.patient_name}</button>
                    : a.patient_name}
                  {a.urgent && <span className="ml-2 rounded-full bg-danger px-2 py-0.5 text-xs font-semibold text-white">Urgent</span>}
                </td>
              )}
              {showDoctor && <td className={td}>{a.doctor_name}</td>}
              <td className={td}>{a.speciality}</td>
              <td className={td}>{a.visit_type === "new" ? "New" : "Follow-up"}</td>
              <td className="min-w-48 max-w-xs break-words px-3 py-2.5">
                {a.reason ?? "—"}
                {a.intake_notes && (
                  <details className="mt-1">
                    <summary className="cursor-pointer text-xs font-medium text-accent">Intake answers</summary>
                    <pre className="mt-1 whitespace-pre-wrap break-words font-sans text-xs text-muted">{a.intake_notes}</pre>
                  </details>
                )}
              </td>
              {showVia && <td className={td}>{viaLabel[a.booked_via] ?? a.booked_via}</td>}
              <td className={td}>
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${pill[a.status] ?? pill.booked}`}>{a.status}</span>
                {a.request && <span className="mt-1 block text-xs text-info">{a.request}</span>}
              </td>
              <td className={`${td} flex gap-2`}>
                {a.status === "booked" && onCancel && <button className="btn btn-danger py-1" onClick={() => onCancel(a)}>Cancel</button>}
                {a.status === "booked" && onComplete && <button className="btn py-1" onClick={() => onComplete(a)}>Mark completed</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
