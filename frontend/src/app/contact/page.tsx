import type { Metadata } from "next";
import Link from "next/link";
import { clinic } from "@/lib/clinic";
import { ContactForm } from "./ContactForm";

export const metadata: Metadata = {
  title: "Contact us",
  description: "Find NetraCare's address, phone number and opening hours, or send us a message.",
};

export default function ContactPage() {
  return (
    <main>
      <section className="border-b border-line bg-gradient-to-b from-accent-soft to-bg">
        <div className="mx-auto grid max-w-4xl gap-4 px-4 py-16 text-center">
          <h1 className="text-4xl font-bold tracking-tight">Contact us</h1>
          <p className="mx-auto max-w-2xl text-lg text-muted text-pretty">
            Questions about a visit, a report or our services? Call, drop by, or send us a message.
          </p>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-8 px-4 py-16 lg:grid-cols-[1fr_1.3fr]">
        <div className="grid content-start gap-4">
          <div className="card gap-2">
            <h2 className="font-semibold">Phone</h2>
            <a href={`tel:${clinic.phone.replace(/\s/g, "")}`} className="text-accent">{clinic.phone}</a>
            <p className="text-sm text-muted">For changes within 2 hours of your appointment, please call the front desk.</p>
          </div>
          <div className="card gap-2">
            <h2 className="font-semibold">Email</h2>
            <a href={`mailto:${clinic.email}`} className="text-accent">{clinic.email}</a>
          </div>
          <div className="card gap-2">
            <h2 className="font-semibold">Address</h2>
            <address className="not-italic text-muted">{clinic.address.map((l) => <div key={l}>{l}</div>)}</address>
          </div>
          <div className="card gap-2">
            <h2 className="font-semibold">Opening hours</h2>
            <dl className="grid gap-2 text-sm">
              {clinic.hours.map((h) => (
                <div key={h.days} className="flex flex-wrap justify-between gap-x-4">
                  <dt className="text-muted">{h.days}</dt>
                  <dd>{h.time}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
        <div className="grid content-start gap-4">
          <ContactForm />
          <div className="card items-center gap-3 sm:flex sm:justify-between">
            <p className="text-sm text-muted">Want an appointment? Book online and pick a time that suits you.</p>
            <Link href="/login" className="btn btn-primary w-fit shrink-0">Book online</Link>
          </div>
        </div>
      </section>
    </main>
  );
}
