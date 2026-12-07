import Link from "next/link";
import { clinic, services } from "@/lib/clinic";
import { DoctorsGrid } from "@/components/DoctorsGrid";
import { Logo } from "@/components/Logo";

const steps = [
  { title: "Log in", text: "Use your mobile number and name. New here? Your patient record is created automatically." },
  { title: "Pick a doctor and day", text: "Choose a speciality, a new consultation (20 min) or a follow-up (10 min), and a date." },
  { title: "Choose a free slot", text: "Only times that are genuinely open are shown. Click one and you are booked." },
];

export default function Home() {
  return (
    <main>
      {/* Hero */}
      <section className="border-b border-line bg-gradient-to-b from-accent-soft to-bg">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 md:grid-cols-[1.2fr_1fr] md:py-24">
          <div className="grid gap-5">
            <span className="w-fit rounded-full bg-surface px-3 py-1 text-xs font-medium text-accent">
              Open Monday to Saturday
            </span>
            <h1 className="text-4xl font-bold tracking-tight text-balance md:text-5xl">
              Clear vision starts with expert eye care.
            </h1>
            <p className="max-w-xl text-lg text-muted text-pretty">
              NetraCare brings specialists in cataract, glaucoma, retina, cornea and children&apos;s eye health under one roof.
              See available times and book your visit online in under a minute.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link href="/login" className="btn btn-primary px-5 py-2.5 text-base">Book an appointment</Link>
              <Link href="/about" className="btn px-5 py-2.5 text-base">About the clinic</Link>
            </div>
          </div>
          <div className="card justify-items-center gap-4 p-8 text-center">
            <Logo className="h-20 w-20" />
            <div className="grid gap-1">
              <span className="text-sm text-muted">Today&apos;s OPD</span>
              <span className="text-lg font-semibold">9:00 AM – 6:00 PM</span>
              <span className="text-sm text-muted">Lunch 1:00 – 2:00 PM</span>
            </div>
            <a href={`tel:${clinic.phone.replace(/\s/g, "")}`} className="text-sm font-medium text-accent">Call {clinic.phone}</a>
          </div>
        </div>
      </section>

      {/* Services */}
      <section className="mx-auto grid max-w-6xl gap-6 px-4 py-16">
        <div className="grid gap-2">
          <h2 className="text-3xl font-bold tracking-tight">Our specialities</h2>
          <p className="max-w-2xl text-muted">From routine checks to complex conditions, our doctors cover every part of the eye.</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {services.map((s) => (
            <div key={s.name} className="card content-start gap-2">
              <h3 className="font-semibold">{s.name}</h3>
              <p className="text-sm text-muted">{s.text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Doctors */}
      <section className="border-y border-line bg-surface">
        <div className="mx-auto grid max-w-6xl gap-6 px-4 py-16">
          <div className="grid gap-2">
            <h2 className="text-3xl font-bold tracking-tight">Meet our doctors</h2>
            <p className="max-w-2xl text-muted">Experienced ophthalmologists, each with their own areas of focus.</p>
          </div>
          <DoctorsGrid />
        </div>
      </section>

      {/* How booking works */}
      <section className="mx-auto grid max-w-6xl gap-6 px-4 py-16">
        <h2 className="text-3xl font-bold tracking-tight">Booking in three steps</h2>
        <ol className="grid gap-4 md:grid-cols-3">
          {steps.map((s, i) => (
            <li key={s.title} className="card content-start gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-full bg-accent font-semibold text-white dark:text-bg">{i + 1}</span>
              <h3 className="font-semibold">{s.title}</h3>
              <p className="text-sm text-muted">{s.text}</p>
            </li>
          ))}
        </ol>
        <div className="card items-center gap-4 md:flex md:justify-between">
          <div>
            <h3 className="text-lg font-semibold">Ready to book?</h3>
            <p className="text-sm text-muted">You can cancel online up to 2 hours before your appointment.</p>
          </div>
          <Link href="/login" className="btn btn-primary w-fit">Book now</Link>
        </div>
      </section>
    </main>
  );
}
