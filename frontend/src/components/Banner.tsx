import type { Notice } from "@/lib/utils";

const styles = {
  ok: "bg-ok-soft text-ok",
  error: "bg-danger-soft text-danger",
  info: "bg-info-soft text-info",
};

export function Banner({ notice }: { notice: Notice }) {
  if (!notice) return null;
  return (
    <div className={`rounded-lg px-4 py-3 text-sm ${styles[notice.kind]}`} role="status">
      {notice.text}
    </div>
  );
}
