"use client";

import { useEffect, useState } from "react";
import { api, type Fact } from "@/lib/api";
import { errText } from "@/lib/utils";

/** One general eye fact from the LLM. The caveat text comes from the backend code, not the model. */
export function FactCard() {
  const [fact, setFact] = useState<Fact | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let live = true;
    api.fact()
      .then((f) => { if (live) setFact(f); })
      .catch((e) => { if (live) setError(errText(e)); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, []);

  async function refresh() {
    setLoading(true); setError(null);
    try {
      setFact(await api.fact(fact?.fact));
    } catch (e) {
      setError(errText(e));
    }
    setLoading(false);
  }

  return (
    <section className="card bg-accent-soft" aria-live="polite">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">Fact of the Day</h2>
        <button className="btn py-1" disabled={loading} onClick={refresh}>{loading ? "Loading…" : "Refresh"}</button>
      </div>
      {fact && <p>{fact.fact}</p>}
      {fact && <p className="text-xs text-muted">{fact.caveat}</p>}
      {error && <p className="text-sm text-muted">{error}</p>}
    </section>
  );
}
