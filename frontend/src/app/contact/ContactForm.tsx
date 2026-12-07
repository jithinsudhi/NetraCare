"use client";

import { useState, type FormEvent } from "react";
import { Banner } from "@/components/Banner";
import type { Notice } from "@/lib/utils";

const empty = { name: "", mobile: "", email: "", message: "" };

/**
 * The backend has no endpoint for messages, so this form only validates and confirms on screen.
 * Wire `submit` to an API route or email service to make it deliver messages.
 */
export function ContactForm() {
  const [form, setForm] = useState(empty);
  const [notice, setNotice] = useState<Notice>(null);

  const set = (k: keyof typeof empty) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [k]: e.target.value }));

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!form.name.trim() || !form.message.trim()) {
      setNotice({ kind: "error", text: "Please enter your name and a message." });
      return;
    }
    if (form.mobile && !/^\d{10}$/.test(form.mobile)) {
      setNotice({ kind: "error", text: "Mobile number should be 10 digits." });
      return;
    }
    setNotice({
      kind: "ok",
      text: `Thanks, ${form.name.trim()}. This is a demo site, so your message was not sent anywhere. To book, use the online booking.`,
    });
    setForm(empty);
  }

  return (
    <form className="card gap-4" onSubmit={submit} noValidate>
      <h2 className="text-xl font-semibold">Send us a message</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="field">Name *
          <input className="input w-full" value={form.name} onChange={set("name")} autoComplete="name" />
        </label>
        <label className="field">Mobile
          <input className="input w-full" value={form.mobile} onChange={set("mobile")} inputMode="numeric" maxLength={10} autoComplete="tel" />
        </label>
      </div>
      <label className="field">Email
        <input className="input w-full" type="email" value={form.email} onChange={set("email")} autoComplete="email" />
      </label>
      <label className="field">Message *
        <textarea className="input min-h-32 w-full" value={form.message} onChange={set("message")} />
      </label>
      <Banner notice={notice} />
      <button type="submit" className="btn btn-primary w-fit">Send message</button>
    </form>
  );
}
