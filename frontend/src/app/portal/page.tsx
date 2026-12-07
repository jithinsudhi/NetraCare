import type { Metadata } from "next";
import { Portal } from "./Portal";

export const metadata: Metadata = { title: "My portal" };

export default function PortalPage() {
  return (
    <main className="mx-auto max-w-6xl px-4 py-10">
      <Portal />
    </main>
  );
}
