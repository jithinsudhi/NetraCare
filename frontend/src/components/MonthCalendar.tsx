import type { Appointment } from "@/lib/api";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const two = (n: number) => String(n).padStart(2, "0");

/** "YYYY-MM" moved by `by` months. */
const shiftMonth = (month: string, by: number) => {
  const [y, m] = month.split("-").map(Number);
  const d = new Date(y, m - 1 + by, 1);
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}`;
};

export const monthLabel = (month: string) => {
  const [y, m] = month.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString("en-GB", { month: "long", year: "numeric" });
};

/** One month as a grid, with the number of appointments on each day. Cancelled ones are not counted. */
export function MonthCalendar({
  month, selected, today, appointments, onMonth, onSelect,
}: {
  month: string; // YYYY-MM
  selected: string; // YYYY-MM-DD, or "" for none
  today: string;
  appointments: Appointment[];
  onMonth: (month: string) => void;
  onSelect: (date: string) => void;
}) {
  const [y, m] = month.split("-").map(Number);
  const blanks = (new Date(y, m - 1, 1).getDay() + 6) % 7; // weeks start on Monday
  const days = new Date(y, m, 0).getDate();
  const counts: Record<string, number> = {};
  for (const a of appointments) if (a.status !== "cancelled") counts[a.date] = (counts[a.date] ?? 0) + 1;

  return (
    <div className="card max-w-2xl">
      <div className="flex items-center justify-between">
        <button className="btn py-1" aria-label="Previous month" onClick={() => onMonth(shiftMonth(month, -1))}>‹</button>
        <h3 className="text-lg font-semibold">{monthLabel(month)}</h3>
        <button className="btn py-1" aria-label="Next month" onClick={() => onMonth(shiftMonth(month, 1))}>›</button>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center text-sm">
        {WEEKDAYS.map((d) => <span key={d} className="text-xs font-semibold text-muted">{d}</span>)}
        {Array.from({ length: blanks }, (_, i) => <span key={`blank-${i}`} />)}
        {Array.from({ length: days }, (_, i) => {
          const date = `${month}-${two(i + 1)}`;
          const count = counts[date] ?? 0;
          const isSelected = date === selected;
          return (
            <button
              key={date}
              aria-pressed={isSelected}
              aria-label={`${date}: ${count} appointment${count === 1 ? "" : "s"}`}
              className={`grid min-h-14 content-start justify-items-center gap-1 rounded-lg border p-1 tabular-nums transition hover:border-accent ${
                isSelected ? "border-accent ring-2 ring-accent/40" : "border-line"
              }`}
              onClick={() => onSelect(isSelected ? "" : date)}
            >
              <span className={date === today ? "font-bold text-accent underline" : ""}>{i + 1}</span>
              {count > 0 && <span className="rounded-full bg-accent-soft px-2 text-xs font-medium text-accent">{count}</span>}
            </button>
          );
        })}
      </div>
    </div>
  );
}
