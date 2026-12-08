"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, type ChatReply } from "@/lib/api";
import { errText } from "@/lib/utils";

const MESSAGE_MAX = 500;
const HISTORY_MAX = 6;

type Entry =
  | { role: "user"; text: string; failed?: boolean }
  | { role: "assistant"; text: string; type: ChatReply["type"] | "error"; sources: string[] };

/** Patient chat. The conversation lives only here: "New chat" or logging out clears it. */
export function ChatPanel() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const conversation = useRef(0); // a reply that arrives after "New chat" is dropped
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "smooth" });
  }, [entries, busy]);

  async function send(e: FormEvent) {
    e.preventDefault();
    const message = text.trim();
    if (!message || busy) return;
    const mine = conversation.current;
    // Failed turns are shown on screen but are not part of the conversation.
    const history = entries
      .filter((m) => (m.role === "user" ? !m.failed : m.type !== "error"))
      .slice(-HISTORY_MAX)
      .map((m) => ({ role: m.role, text: m.text }));
    setEntries((all) => [...all, { role: "user", text: message }]);
    setText("");
    setBusy(true);
    let reply: Entry;
    let failed = false;
    try {
      const r = await api.chat(message, history);
      reply = { role: "assistant", text: r.text, type: r.type, sources: r.sources };
    } catch (err) {
      failed = true;
      reply = { role: "assistant", text: errText(err), type: "error", sources: [] };
    }
    if (conversation.current !== mine) return;
    setEntries((all) => {
      const next = failed ? all.map((m, i) => (i === all.length - 1 && m.role === "user" ? { ...m, failed } : m)) : all;
      return [...next, reply];
    });
    if (failed) setText(message); // so the patient can simply try again
    setBusy(false);
  }

  function newChat() {
    conversation.current += 1;
    setEntries([]);
    setText("");
    setBusy(false);
  }

  return (
    <section className="card" aria-labelledby="chat-title">
      <div className="flex items-center justify-between gap-3">
        <h2 id="chat-title" className="text-xl font-semibold">Ask NetraCare</h2>
        <button type="button" className="btn py-1" disabled={entries.length === 0} onClick={newChat}>New chat</button>
      </div>
      <p className="text-xs text-muted">
        Answers come from clinic documents. The assistant cannot diagnose or book. In an emergency, come to the clinic now.
      </p>
      <div ref={logRef} className="flex max-h-96 flex-col gap-3 overflow-y-auto" aria-live="polite">
        {entries.length === 0 && (
          <p className="text-sm text-muted">Ask about timings, fees, procedures, or describe what you notice with your eyes.</p>
        )}
        {entries.map((m, i) =>
          m.role === "user" ? (
            <p key={i} className="max-w-[85%] self-end whitespace-pre-wrap break-words rounded-lg bg-accent-soft px-3 py-2 text-sm">
              {m.text}
            </p>
          ) : (
            <div
              key={i}
              role={m.type === "emergency" ? "alert" : undefined}
              className={`grid max-w-[85%] gap-1 self-start rounded-lg px-3 py-2 text-sm ${
                m.type === "emergency"
                  ? "border-2 border-danger bg-danger-soft font-semibold text-danger"
                  : m.type === "error" ? "bg-info-soft text-info" : "border border-line"
              }`}
            >
              <p className="whitespace-pre-wrap break-words">{m.text}</p>
              {m.sources.length > 0 && <p className="text-xs italic text-muted">Sources: {m.sources.join("; ")}</p>}
              {m.type === "booking" && <a className="font-medium text-accent underline" href="#book">Go to the booking form</a>}
            </div>
          ),
        )}
        {busy && <p className="text-sm text-muted">Thinking…</p>}
      </div>
      <form className="flex gap-2" onSubmit={send}>
        <input
          className="input min-w-0 flex-1" value={text} maxLength={MESSAGE_MAX} aria-label="Your message"
          placeholder="Type your question" onChange={(e) => setText(e.target.value)}
        />
        <button className="btn btn-primary" disabled={busy || !text.trim()}>Send</button>
      </form>
    </section>
  );
}
