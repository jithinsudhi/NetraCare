"use client";

import { useState, type FormEvent } from "react";
import { api, type SearchResult } from "@/lib/api";
import { errText } from "@/lib/utils";

const columns = [
  { key: "keyword", title: "Keyword (BM25)" },
  { key: "vector", title: "Vector (embeddings)" },
  { key: "hybrid", title: "Hybrid (used by the chat)" },
] as const;

/** Staff view of which chunks each search finds for a question. */
export function SearchDebug() {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<SearchResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function search(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.searchDebug(query.trim()));
    } catch (err) {
      setError(errText(err));
    }
    setBusy(false);
  }

  return (
    <section className="card">
      <h2 className="text-xl font-semibold">Search debug</h2>
      <form className="flex gap-2" onSubmit={search}>
        <input
          className="input min-w-0 flex-1" value={query} maxLength={500} aria-label="Question to search for"
          placeholder="Type a patient question" onChange={(e) => setQuery(e.target.value)}
        />
        <button className="btn" disabled={busy || !query.trim()}>{busy ? "Searching…" : "Search"}</button>
      </form>
      {error && <p className="text-sm text-danger">{error}</p>}
      {result?.error && <p className="text-sm text-info">{result.error}</p>}
      {result && (
        <div className="grid gap-3 md:grid-cols-3">
          {columns.map((c) => (
            <div key={c.key} className="grid content-start gap-2">
              <h3 className="font-semibold">{c.title}</h3>
              <ol className="grid gap-2">
                {result[c.key].map((hit, i) => (
                  <li key={hit.chunk_id} className="rounded-lg border border-line p-2 text-sm">
                    <p className="font-medium">{i + 1}. {hit.section}</p>
                    <p className="break-words text-xs text-muted">{hit.source} · score {hit.score}</p>
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
