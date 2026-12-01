import { Bookmark, Clock, Compass, Newspaper } from "lucide-react";
import type { AppView, HealthResponse } from "../types/news";

interface HeaderProps {
  activeView: AppView;
  onSelectView: (view: AppView) => void;
  bookmarkCount: number;
  historyCount: number;
  health: HealthResponse | null;
}

export function Header({
  activeView,
  onSelectView,
  bookmarkCount,
  historyCount,
  health,
}: HeaderProps) {
  const navItems: {
    id: AppView;
    label: string;
    icon: typeof Compass;
    count?: number;
  }[] = [
    { id: "discover", label: "Discover", icon: Compass },
    { id: "bookmarks", label: "Bookmarks", icon: Bookmark, count: bookmarkCount },
    { id: "history", label: "Reading History", icon: Clock, count: historyCount },
  ];

  const dbConnected = health?.database.status === "connected";
  const providerReady = health?.newsProvider.status === "configured";

  return (
    <header className="border-b border-stone-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={() => onSelectView("discover")}
          className="flex items-center gap-3 text-left focus:outline-none"
        >
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm">
            <Newspaper className="h-5 w-5" />
          </span>
          <div>
            <span className="font-editorial block text-2xl font-bold tracking-tight text-slate-900">
              PulseWire
            </span>
            <span className="block text-xs font-medium text-slate-500">
              Editorial News Aggregator
            </span>
          </div>
        </button>

        <nav className="flex items-center gap-1 rounded-xl border border-stone-200 bg-stone-100/80 p-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeView === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectView(item.id)}
                className={`flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
                {typeof item.count === "number" && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-xs font-semibold ${
                      isActive
                        ? "bg-slate-900 text-white"
                        : "bg-stone-200 text-slate-700"
                    }`}
                  >
                    {item.count}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {health && (
          <div className="hidden items-center gap-2 text-xs text-slate-500 lg:flex">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-medium ${
                providerReady
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                  : "border-amber-200 bg-amber-50 text-amber-700"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  providerReady ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              {providerReady
                ? `Feed: ${health.newsProvider.provider?.toUpperCase()}`
                : "API Key Needed"}
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-medium ${
                dbConnected
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                  : "border-rose-200 bg-rose-50 text-rose-700"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  dbConnected ? "bg-emerald-500" : "bg-rose-500"
                }`}
              />
              {dbConnected ? "MongoDB Connected" : "MongoDB Offline"}
            </span>
          </div>
        )}
      </div>
    </header>
  );
}
