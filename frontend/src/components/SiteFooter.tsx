import Link from "next/link";
import { clinic } from "@/lib/clinic";
import { Logo } from "./Logo";

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-line bg-surface">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:grid-cols-2 lg:grid-cols-4">
        <div className="grid content-start gap-2">
          <span className="flex items-center gap-2 font-semibold"><Logo className="h-6 w-6" /> NetraCare</span>
          <p className="text-sm text-muted">Specialist eye care for the whole family.</p>
        </div>
        <div className="grid content-start gap-2 text-sm">
          <span className="font-semibold">Pages</span>
          <Link href="/" className="text-muted hover:text-ink">Home</Link>
          <Link href="/about" className="text-muted hover:text-ink">About us</Link>
          <Link href="/contact" className="text-muted hover:text-ink">Contact us</Link>
          <Link href="/login" className="text-muted hover:text-ink">Book an appointment</Link>
        </div>
        <div className="grid content-start gap-2 text-sm">
          <span className="font-semibold">Visit us</span>
          <address className="not-italic text-muted">{clinic.address.map((l) => <div key={l}>{l}</div>)}</address>
          <span className="text-muted">{clinic.phone}</span>
        </div>
        <div className="grid content-start gap-2 text-sm">
          <span className="font-semibold">Hours</span>
          {clinic.hours.map((h) => (
            <div key={h.days} className="text-muted"><div className="text-ink">{h.days}</div>{h.time}</div>
          ))}
        </div>
      </div>
      <p className="border-t border-line px-4 py-4 text-center text-xs text-muted">
        NetraCare is a demo. All clinic details, doctors and patients are fictional.
      </p>
    </footer>
  );
}
