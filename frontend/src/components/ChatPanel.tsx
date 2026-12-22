"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, ApiError, type ChatReply } from "@/lib/api";
import { errText } from "@/lib/utils";

const MESSAGE_MAX = 500;

type Entry =
  | { role: "user"; text: string }
  | { role: "assistant"; text: string; type: ChatReply["type"] | "error"; sources: string[]; skills?: string[]; partners?: string[] };

/** Only has to be different for each chat: the server keys it to the logged-in patient. */
const newThreadId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

/**
 * The booking agent's chat. The server remembers the conversation by thread id; "New chat" or logging out
 * starts a new one. Nothing is booked, moved or cancelled until Confirm is pressed on the card.
 */
export function ChatPanel({ onChanged }: { onChanged: () => void }) {
  const [thread, setThread] = useState(newThreadId);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [pending, setPending] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const conversation = useRef(0); // a reply that arrives after "New chat" is dropped
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "smooth" });
  }, [entries, pending, busy]);

  async function request(shown: string, body: { message: string } | { confirm: boolean }) {
    const mine = conversation.current;
    const card = pending;
    setEntries((all) => [...all, { role: "user", text: shown }]);
    setPending(null); // a typed message while a card is waiting counts as No
    setBusy(true);
    let reply: Entry;
    let next: string | null = null;
    let failed = false;
    try {
      const r = await api.chat({ thread_id: thread, ...body });
      reply = { role: "assistant", text: r.text, type: r.type, sources: r.sources, skills: r.skills, partners: r.partners };
      next = r.pending_action?.summary ?? null;
    } catch (err) {
      failed = true;
      reply = { role: "assistant", text: errText(err), type: "error", sources: [] };
      // The action may still be waiting on the server, unless it says there is nothing to confirm.
      if ("confirm" in body && !(err instanceof ApiError && err.reason === "NOTHING_PENDING")) next = card;
    }
    onChanged(); // appointments may have changed
    if (conversation.current !== mine) return;
    setEntries((all) => [...all, reply]);
    setPending(next);
    if (failed && "message" in body) setText(body.message); // so the patient can simply try again
    setBusy(false);
  }

  function send(e: FormEvent) {
    e.preventDefault();
    const message = text.trim();
    if (!message || busy) return;
    setText("");
    request(message, { message });
  }

  function newChat() {
    conversation.current += 1;
    setThread(newThreadId());
    setEntries([]);
    setPending(null);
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
        Ask about the clinic, or to find, book, move or cancel your appointments. Nothing changes until you confirm.
        The assistant cannot diagnose. In an emergency, come to the clinic now.
      </p>
      <div ref={logRef} className="flex max-h-[28rem] flex-col gap-3 overflow-y-auto" aria-live="polite">
        {entries.length === 0 && (
          <p className="text-sm text-muted">Try: &ldquo;Book me a general check-up on Saturday morning, the earliest time.&rdquo;</p>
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
              {(m.partners ?? []).length > 0 && <p className="text-xs italic text-muted">Source: {(m.partners ?? []).join("; ")}</p>}
              {(m.skills ?? []).length > 0 && <p className="text-xs italic text-muted">Skill: {(m.skills ?? []).join(", ")}</p>}
            </div>
          ),
        )}
        {pending && (
          <div className="grid max-w-[85%] gap-2 self-start rounded-lg border-2 border-accent px-3 py-3 text-sm">
            <p className="font-semibold">{pending}</p>
            <div className="flex gap-2">
              <button type="button" className="btn btn-primary py-1" disabled={busy} onClick={() => request("Confirm", { confirm: true })}>
                Confirm
              </button>
              <button type="button" className="btn py-1" disabled={busy} onClick={() => request("No", { confirm: false })}>
                No
              </button>
            </div>
          </div>
        )}
        {busy && <p className="text-sm text-muted">Working…</p>}
      </div>
      <form className="flex gap-2" onSubmit={send}>
        <input
          className="input min-w-0 flex-1" value={text} maxLength={MESSAGE_MAX} aria-label="Your message"
          placeholder="Type your message" onChange={(e) => setText(e.target.value)}
        />
        <button className="btn btn-primary" disabled={busy || !text.trim()}>Send</button>
      </form>
    </section>
  );
}
