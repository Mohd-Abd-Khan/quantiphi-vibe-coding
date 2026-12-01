import { FormEvent, useState } from "react";
import { Loader2, Search, Sparkles, X } from "lucide-react";
import type { DiscoverChatResponse } from "../types/news";

const SAMPLE_PROMPTS = [
  "Find recent artificial intelligence news",
  "Show me global financial market updates",
  "Find technology developments",
  "Latest international sports headlines",
];

interface DiscoveryChatProps {
  onDiscover: (query: string) => Promise<void>;
  onClear: () => void;
  isSearching: boolean;
  activeResult: DiscoverChatResponse | null;
  error: string | null;
}

export function DiscoveryChat({
  onDiscover,
  onClear,
  isSearching,
  activeResult,
  error,
}: DiscoveryChatProps) {
  const [query, setQuery] = useState("");

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed || isSearching) return;
    await onDiscover(trimmed);
  };

  const handleChipClick = async (prompt: string) => {
    setQuery(prompt);
    await onDiscover(prompt);
  };

  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4 shadow-xs sm:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-50 text-indigo-700">
            <Sparkles className="h-4 w-4" />
          </span>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Conversational News Discovery
            </h2>
            <p className="text-xs text-slate-500">
              Ask in natural language — backend query interpretation maps your request to live search parameters.
            </p>
          </div>
        </div>
        {activeResult && (
          <button
            type="button"
            onClick={() => {
              setQuery("");
              onClear();
            }}
            className="inline-flex items-center gap-1 rounded-lg border border-stone-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-stone-50"
          >
            <X className="h-3.5 w-3.5" />
            Clear search
          </button>
        )}
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder='Try "Find recent artificial intelligence news" or "Show me global financial market updates"'
            className="w-full rounded-xl border border-stone-300 bg-stone-50/70 py-2.5 pr-4 pl-10 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:ring-2 focus:ring-indigo-100 focus:outline-none"
          />
        </div>
        <button
          type="submit"
          disabled={isSearching || query.trim().length < 2}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isSearching ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Discovering...
            </>
          ) : (
            "Discover"
          )}
        </button>
      </form>

      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        <span className="text-xs font-medium text-slate-400">Try:</span>
        {SAMPLE_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            onClick={() => handleChipClick(prompt)}
            disabled={isSearching}
            className="rounded-full border border-stone-200 bg-stone-50 px-2.5 py-1 text-xs text-slate-600 transition-colors hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-800 disabled:opacity-50"
          >
            {prompt}
          </button>
        ))}
      </div>

      {activeResult && (
        <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl border border-indigo-100 bg-indigo-50/60 px-3.5 py-2 text-xs text-indigo-900">
          <span className="font-semibold">Interpreted:</span>
          <span>{activeResult.explanation}</span>
          <span className="text-indigo-400">|</span>
          <span className="font-medium">
            {activeResult.articles.length} result{activeResult.articles.length === 1 ? "" : "s"} shown
          </span>
        </div>
      )}

      {error && (
        <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}
    </section>
  );
}
