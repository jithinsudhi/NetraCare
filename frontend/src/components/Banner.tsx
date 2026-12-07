"use client";

import { useEffect, useRef } from "react";
import type { Notice } from "@/lib/utils";

const styles = {
  ok: "bg-ok-soft text-ok",
  error: "bg-danger-soft text-danger",
  info: "bg-info-soft text-info",
};

export function Banner({ notice }: { notice: Notice }) {
  const emergencyRef = useRef<HTMLDivElement>(null);
  // The booking form sits further down the page: bring an emergency message into view.
  useEffect(() => {
    if (notice?.emergency) emergencyRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [notice]);

  if (!notice) return null;
  return (
    <div className="grid gap-2">
      {notice.emergency && (
        <div ref={emergencyRef} role="alert" className="rounded-lg border-2 border-danger bg-danger-soft px-4 py-4 text-lg font-semibold text-danger">
          {notice.emergency}
        </div>
      )}
      <div className={`rounded-lg px-4 py-3 text-sm ${styles[notice.kind]}`} role="status">
        {notice.text}
      </div>
    </div>
  );
}
