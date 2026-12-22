import type { UrgentCase } from "@/lib/api";

const label = (category: string) => category.replaceAll("_", " ");

/** Unseen urgent cases, shown to Staff at the very top. */
export function UrgentList({ cases, onSeen }: { cases: UrgentCase[]; onSeen: (c: UrgentCase) => void }) {
  if (cases.length === 0) return null;
  return (
    <section className="grid gap-3 rounded-xl border-2 border-danger bg-danger-soft p-4" aria-live="assertive">
      <h2 className="text-xl font-semibold text-danger">Urgent cases ({cases.length})</h2>
      {cases.map((c) => (
        <div key={c.id} className="flex flex-wrap items-start justify-between gap-3 rounded-lg bg-surface p-3">
          <div className="grid min-w-0 gap-1 text-sm">
            <p className="font-semibold">{c.patient_name} · {c.mobile}</p>
            <p className="break-words">&ldquo;{c.reason}&rdquo;</p>
            <p className="text-danger">{label(c.category)}: {c.why}</p>
            <p className="text-muted">
              {new Date(c.created_at).toLocaleString("en-GB")} · {c.source === "chat" ? "From chat" : c.source === "mcp" ? "From MCP (partner app)" : c.appointment_id ? `Booking ${c.appointment_id}` : "Not booked"}
            </p>
          </div>
          <button className="btn py-1" onClick={() => onSeen(c)}>Mark seen</button>
        </div>
      ))}
    </section>
  );
}
