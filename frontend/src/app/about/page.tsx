import type { Metadata } from "next";
import Link from "next/link";
import { DoctorsGrid } from "@/components/DoctorsGrid";

export const metadata: Metadata = {
  title: "About us",
  description: "Learn about NetraCare, our approach to eye care and our team of specialists.",
};

const values = [
  { title: "Specialists, not generalists", text: "Every doctor focuses on specific parts of the eye, so you see the right person the first time." },
  { title: "Honest scheduling", text: "We only offer times a doctor is actually in clinic, never during surgery sessions or days off." },
  { title: "Care for all ages", text: "From a child's first eye test to cataract surgery later in life, the whole family is welcome." },
  { title: "Respect for your time", text: "Short, fixed slots (20 minutes for new consultations, 10 for follow-ups) keep the waiting room moving." },
];

const facts = [
  { value: "5", label: "Specialist doctors" },
  { value: "9", label: "Eye specialities" },
  { value: "6", label: "Days a week" },
];

export default function AboutPage() {
  return (
    <main>
      <section className="border-b border-line bg-gradient-to-b from-accent-soft to-bg">
        <div className="mx-auto grid max-w-4xl gap-4 px-4 py-16 text-center">
          <h1 className="text-4xl font-bold tracking-tight">About NetraCare</h1>
          <p className="mx-auto max-w-2xl text-lg text-muted text-pretty">
            &ldquo;Netra&rdquo; means eye. We started NetraCare with a simple idea: specialist eye care should be easy to reach,
            easy to book and easy to understand.
          </p>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-10 px-4 py-16 md:grid-cols-2">
        <div className="grid content-start gap-4">
          <h2 className="text-3xl font-bold tracking-tight">Our story</h2>
          <p className="text-muted">
            NetraCare is a neighbourhood eye clinic with the depth of a hospital department. Our team covers cataract,
            glaucoma, retina, cornea, dry eye, refractive care, squint and paediatric ophthalmology.
          </p>
          <p className="text-muted">
            We run outpatient sessions every morning and afternoon from Monday to Saturday. Some sessions are reserved for
            surgery, and our online booking knows this, so the times you see are times a doctor is really available.
          </p>
        </div>
        <div className="grid grid-cols-3 gap-4 self-center">
          {facts.map((f) => (
            <div key={f.label} className="card justify-items-center gap-1 text-center">
              <span className="text-3xl font-bold text-accent">{f.value}</span>
              <span className="text-xs text-muted">{f.label}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="border-y border-line bg-surface">
        <div className="mx-auto grid max-w-6xl gap-6 px-4 py-16">
          <h2 className="text-3xl font-bold tracking-tight">What we stand for</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {values.map((v) => (
              <div key={v.title} className="grid content-start gap-2 rounded-xl border border-line p-5">
                <h3 className="font-semibold">{v.title}</h3>
                <p className="text-sm text-muted">{v.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-6 px-4 py-16">
        <h2 className="text-3xl font-bold tracking-tight">Our team</h2>
        <DoctorsGrid />
        <div className="flex flex-wrap gap-3 pt-2">
          <Link href="/login" className="btn btn-primary">Book with our team</Link>
          <Link href="/contact" className="btn">Get in touch</Link>
        </div>
      </section>
    </main>
  );
}
