import { FormEvent, useState } from "react";
import { Bot, Loader2, Send } from "lucide-react";
import { newsApi } from "../api/client";
import type { Article } from "../types/news";

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  text: string;
}

const SUGGESTED_QUESTIONS = [
  "What is the main point of this article?",
  "What are the important findings?",
  "Explain this article in simple language.",
  "What are the possible implications?",
];

interface ArticleChatbotProps {
  article: Article;
}

export function ArticleChatbot({ article }: ArticleChatbotProps) {
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [isAsking, setIsAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const askQuestion = async (q: string) => {
    const trimmed = q.trim();
    if (trimmed.length < 2 || isAsking) return;

    const userTurn: ChatTurn = {
      id: `u-${Date.now()}`,
      role: "user",
      text: trimmed,
    };
    setTurns((prev) => [...prev, userTurn]);
    setQuestion("");
    setError(null);
    setIsAsking(true);

    try {
      const response = await newsApi.askArticle(article, trimmed);
      setTurns((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: response.answer,
        },
      ]);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to get a response for this question."
      );
    } finally {
      setIsAsking(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await askQuestion(question);
  };

  return (
    <div className="flex h-full flex-col rounded-xl border border-stone-200 bg-stone-50/70">
      <div className="flex items-center justify-between gap-2 border-b border-stone-200 bg-white px-4 py-3 rounded-t-xl">
        <div className="flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-50 text-indigo-700">
            <Bot className="h-4 w-4" />
          </span>
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Ask This Article
            </h3>
            <p className="text-[11px] text-slate-500">
              Context-grounded Q&amp;A (simulated backend AI)
            </p>
          </div>
        </div>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto p-4 max-h-72 lg:max-h-96">
        {turns.length === 0 ? (
          <div className="space-y-2.5">
            <p className="text-xs leading-relaxed text-slate-600">
              Ask a question grounded in this article&apos;s available text, or
              choose a prompt below:
            </p>
            <div className="flex flex-col gap-1.5">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => askQuestion(q)}
                  disabled={isAsking}
                  className="rounded-lg border border-stone-200 bg-white px-3 py-2 text-left text-xs font-medium text-slate-700 transition-colors hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-900 disabled:opacity-50"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          turns.map((turn) => (
            <div
              key={turn.id}
              className={`rounded-xl px-3.5 py-2.5 text-xs leading-relaxed whitespace-pre-line ${
                turn.role === "user"
                  ? "ml-6 bg-slate-900 text-white"
                  : "mr-4 border border-stone-200 bg-white text-slate-700"
              }`}
            >
              {turn.text}
            </div>
          ))
        )}

        {isAsking && (
          <div className="mr-4 flex items-center gap-2 rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 text-xs text-slate-500">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
            Analyzing article context...
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}
      </div>

      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 border-t border-stone-200 bg-white p-3 rounded-b-xl"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about this story..."
          className="flex-1 rounded-lg border border-stone-300 bg-stone-50 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
        />
        <button
          type="submit"
          disabled={isAsking || question.trim().length < 2}
          aria-label="Send question"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white transition-colors hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" />
        </button>
      </form>
    </div>
  );
}
