import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, RefreshCw } from "lucide-react";
import { newsApi } from "./api/client";
import { ArticleCard } from "./components/ArticleCard";
import { ArticleSkeleton } from "./components/ArticleSkeleton";
import { CategoryBar } from "./components/CategoryBar";
import { DiscoveryChat } from "./components/DiscoveryChat";
import { Header } from "./components/Header";
import { ReadingModal } from "./components/ReadingModal";
import { SavedView } from "./components/SavedView";
import { useInfiniteScroll } from "./hooks/useInfiniteScroll";
import type {
  AppView,
  Article,
  DiscoverChatResponse,
  HealthResponse,
  HistoryEntry,
  NewsCategory,
  SavedBookmark,
  SummarizeResponse,
} from "./types/news";

interface ToastState {
  type: "success" | "error";
  message: string;
}

const PAGE_LIMIT = 9;

export function App() {
  const [activeView, setActiveView] = useState<AppView>("discover");
  const [activeCategory, setActiveCategory] = useState<NewsCategory>("Tech");
  const [health, setHealth] = useState<HealthResponse | null>(null);

  // Main feed state
  const [articles, setArticles] = useState<Article[]>([]);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(true);
  const [feedLoading, setFeedLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [feedError, setFeedError] = useState<string | null>(null);

  // Feature 2: Conversational discovery state
  const [discoveryResult, setDiscoveryResult] = useState<DiscoverChatResponse | null>(
    null
  );
  const [discoveryLoading, setDiscoveryLoading] = useState(false);
  const [discoveryError, setDiscoveryError] = useState<string | null>(null);

  // Persistence state (MongoDB)
  const [bookmarks, setBookmarks] = useState<SavedBookmark[]>([]);
  const [bookmarksLoading, setBookmarksLoading] = useState(false);
  const [bookmarksError, setBookmarksError] = useState<string | null>(null);

  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  // Summarization cache (prevents duplicate API requests per article)
  const [summaries, setSummaries] = useState<Record<string, SummarizeResponse>>({});

  // Reading modal & toast feedback
  const [selectedArticle, setSelectedArticle] = useState<Article | null>(null);
  const [toast, setToast] = useState<ToastState | null>(null);

  const showToast = useCallback((type: ToastState["type"], message: string) => {
    setToast({ type, message });
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 3500);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const bookmarkedIds = useMemo(
    () => new Set(bookmarks.map((b) => b.articleId)),
    [bookmarks]
  );

  const historyIds = useMemo(
    () => new Set(history.map((h) => h.articleId)),
    [history]
  );

  const loadHealth = useCallback(async () => {
    try {
      const data = await newsApi.getHealth();
      setHealth(data);
    } catch {
      // Health badge silently stays hidden if backend unreachable
    }
  }, []);

  const loadBookmarks = useCallback(async () => {
    setBookmarksLoading(true);
    setBookmarksError(null);
    try {
      const data = await newsApi.getBookmarks();
      setBookmarks(data.bookmarks);
    } catch (err) {
      setBookmarksError(
        err instanceof Error ? err.message : "Failed to load bookmarks."
      );
    } finally {
      setBookmarksLoading(false);
    }
  }, []);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    setHistoryError(null);
    try {
      const data = await newsApi.getHistory();
      setHistory(data.history);
    } catch (err) {
      setHistoryError(
        err instanceof Error ? err.message : "Failed to load reading history."
      );
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  const loadNewsPage = useCallback(
    async (category: NewsCategory, targetPage: number, append: boolean) => {
      if (append) {
        setLoadingMore(true);
      } else {
        setFeedLoading(true);
        setFeedError(null);
      }

      try {
        const res = await newsApi.getNews(category, targetPage, PAGE_LIMIT);
        setArticles((prev) => {
          if (!append) return res.articles;
          const seen = new Set(prev.map((item) => item.id));
          const merged = [...prev];
          for (const art of res.articles) {
            if (!seen.has(art.id)) {
              seen.add(art.id);
              merged.push(art);
            }
          }
          return merged;
        });
        setPage(res.page);
        setHasMore(res.hasMore && res.articles.length > 0);
      } catch (err) {
        const msg =
          err instanceof Error ? err.message : "Failed to load news articles.";
        if (!append) {
          setFeedError(msg);
          setArticles([]);
        } else {
          showToast("error", msg);
          setHasMore(false);
        }
      } finally {
        setFeedLoading(false);
        setLoadingMore(false);
      }
    },
    [showToast]
  );

  // Initial load
  useEffect(() => {
    loadHealth();
    loadBookmarks();
    loadHistory();
  }, [loadHealth, loadBookmarks, loadHistory]);

  // Reload feed on category change
  useEffect(() => {
    loadNewsPage(activeCategory, 1, false);
  }, [activeCategory, loadNewsPage]);

  const handleSelectCategory = (category: NewsCategory) => {
    setDiscoveryResult(null);
    setDiscoveryError(null);
    setActiveView("discover");
    if (category === activeCategory) {
      loadNewsPage(category, 1, false);
    } else {
      setActiveCategory(category);
      setPage(1);
      setHasMore(true);
    }
  };

  const handleLoadMore = useCallback(() => {
    if (discoveryResult || feedLoading || loadingMore || !hasMore) return;
    loadNewsPage(activeCategory, page + 1, true);
  }, [
    discoveryResult,
    feedLoading,
    loadingMore,
    hasMore,
    loadNewsPage,
    activeCategory,
    page,
  ]);

  const sentinelRef = useInfiniteScroll({
    hasMore: !discoveryResult && hasMore && !feedError,
    isLoading: feedLoading || loadingMore,
    onLoadMore: handleLoadMore,
  });

  const handleSummarize = useCallback(
    async (article: Article) => {
      if (summaries[article.id]) return;
      const summary = await newsApi.summarizeArticle(article);
      setSummaries((prev) => ({ ...prev, [article.id]: summary }));
    },
    [summaries]
  );

  const handleToggleBookmark = useCallback(
    async (article: Article) => {
      const currentlySaved = bookmarkedIds.has(article.id);
      try {
        if (currentlySaved) {
          await newsApi.removeBookmark(article.id);
          setBookmarks((prev) =>
            prev.filter((item) => item.articleId !== article.id)
          );
          showToast("success", "Removed from bookmarks.");
        } else {
          const res = await newsApi.addBookmark(article);
          setBookmarks((prev) => {
            const filtered = prev.filter((item) => item.articleId !== article.id);
            return [res.bookmark, ...filtered];
          });
          showToast(
            "success",
            res.alreadyExists ? "Already in bookmarks." : "Saved to bookmarks."
          );
        }
      } catch (err) {
        showToast(
          "error",
          err instanceof Error ? err.message : "Could not update bookmark."
        );
      }
    },
    [bookmarkedIds, showToast]
  );

  const handleAddToHistory = useCallback(
    async (article: Article, silent = false) => {
      try {
        const res = await newsApi.addToHistory(article);
        setHistory((prev) => {
          const filtered = prev.filter((item) => item.articleId !== article.id);
          return [res.entry, ...filtered];
        });
        if (!silent) {
          showToast("success", "Added to reading history.");
        }
      } catch (err) {
        if (!silent) {
          showToast(
            "error",
            err instanceof Error
              ? err.message
              : "Could not update reading history."
          );
        }
      }
    },
    [showToast]
  );

  const handleOpenArticle = useCallback(
    (article: Article) => {
      setSelectedArticle(article);
      // Automatically record opened articles in reading history (silent if DB offline)
      void handleAddToHistory(article, true);
    },
    [handleAddToHistory]
  );

  const handleDiscover = async (query: string) => {
    setDiscoveryLoading(true);
    setDiscoveryError(null);
    try {
      const result = await newsApi.discoverNews(query);
      setDiscoveryResult(result);
    } catch (err) {
      setDiscoveryError(
        err instanceof Error ? err.message : "Conversational search failed."
      );
    } finally {
      setDiscoveryLoading(false);
    }
  };

  const displayedFeedArticles = discoveryResult
    ? discoveryResult.articles
    : articles;

  return (
    <div className="min-h-screen bg-stone-50 text-slate-900 flex flex-col">
      <Header
        activeView={activeView}
        onSelectView={setActiveView}
        bookmarkCount={bookmarks.length}
        historyCount={history.length}
        health={health}
      />

      {activeView === "discover" && (
        <>
          <CategoryBar
            activeCategory={activeCategory}
            onSelectCategory={handleSelectCategory}
            isDiscoveryActive={Boolean(discoveryResult)}
            onResetDiscovery={() => {
              setDiscoveryResult(null);
              setDiscoveryError(null);
            }}
          />

          <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
            <DiscoveryChat
              onDiscover={handleDiscover}
              onClear={() => {
                setDiscoveryResult(null);
                setDiscoveryError(null);
              }}
              isSearching={discoveryLoading}
              activeResult={discoveryResult}
              error={discoveryError}
            />

            <div className="mt-7 mb-5 flex items-baseline justify-between gap-4">
              <div>
                <h1 className="font-editorial text-2xl font-bold text-slate-900 sm:text-3xl">
                  {discoveryResult
                    ? `Discovery: "${discoveryResult.query}"`
                    : `${activeCategory} Headlines`}
                </h1>
                <p className="mt-1 text-sm text-slate-500">
                  {discoveryResult
                    ? "Results retrieved via natural-language query interpretation."
                    : "Curated live reporting with instant 3-point summaries and AI-assisted reading."}
                </p>
              </div>
              {!discoveryResult && !feedLoading && (
                <button
                  type="button"
                  onClick={() => loadNewsPage(activeCategory, 1, false)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-stone-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-stone-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Refresh
                </button>
              )}
            </div>

            {feedError && !discoveryResult && (
              <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-rose-900">
                <div className="flex items-start gap-3">
                  <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
                  <div>
                    <h3 className="text-sm font-semibold">
                      Unable to load {activeCategory} news
                    </h3>
                    <p className="mt-1 text-xs leading-relaxed text-rose-700">
                      {feedError}
                    </p>
                    <button
                      type="button"
                      onClick={() => loadNewsPage(activeCategory, 1, false)}
                      className="mt-3 rounded-lg bg-rose-700 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-rose-800"
                    >
                      Retry Feed
                    </button>
                  </div>
                </div>
              </div>
            )}

            {(feedLoading || discoveryLoading) && (
              <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
                {Array.from({ length: 6 }).map((_, idx) => (
                  <ArticleSkeleton key={idx} />
                ))}
              </div>
            )}

            {!feedLoading &&
              !discoveryLoading &&
              !feedError &&
              displayedFeedArticles.length === 0 && (
                <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-12 text-center">
                  <p className="text-base font-semibold text-slate-900">
                    No matching articles found
                  </p>
                  <p className="mt-1 text-sm text-slate-500">
                    Try another topic or return to the main category headlines.
                  </p>
                </div>
              )}

            {!feedLoading &&
              !discoveryLoading &&
              displayedFeedArticles.length > 0 && (
                <>
                  <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
                    {displayedFeedArticles.map((article) => (
                      <ArticleCard
                        key={article.id}
                        article={article}
                        isBookmarked={bookmarkedIds.has(article.id)}
                        summary={summaries[article.id]}
                        onOpenArticle={handleOpenArticle}
                        onToggleBookmark={handleToggleBookmark}
                        onSummarize={handleSummarize}
                      />
                    ))}
                  </div>

                  {/* Infinite scroll sentinel */}
                  {!discoveryResult && (
                    <div
                      ref={sentinelRef}
                      className="mt-8 flex flex-col items-center justify-center py-6"
                    >
                      {loadingMore ? (
                        <div className="inline-flex items-center gap-2 rounded-full border border-stone-200 bg-white px-4 py-2 text-xs font-medium text-slate-600 shadow-2xs">
                          <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                          Loading more stories...
                        </div>
                      ) : hasMore ? (
                        <button
                          type="button"
                          onClick={handleLoadMore}
                          className="rounded-xl border border-stone-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-stone-50"
                        >
                          Load more stories
                        </button>
                      ) : (
                        <p className="text-xs text-slate-400">
                          You&apos;ve reached the end of {activeCategory} headlines.
                        </p>
                      )}
                    </div>
                  )}
                </>
              )}
          </main>
        </>
      )}

      {activeView === "bookmarks" && (
        <main className="flex-1">
          <SavedView
            mode="bookmarks"
            items={bookmarks.map((b) => ({
              article: b.article,
              timestamp: b.savedAt,
            }))}
            isLoading={bookmarksLoading}
            error={bookmarksError}
            bookmarkedIds={bookmarkedIds}
            summaries={summaries}
            onRetry={loadBookmarks}
            onOpenArticle={handleOpenArticle}
            onToggleBookmark={handleToggleBookmark}
            onSummarize={handleSummarize}
            onGoDiscover={() => setActiveView("discover")}
          />
        </main>
      )}

      {activeView === "history" && (
        <main className="flex-1">
          <SavedView
            mode="history"
            items={history.map((h) => ({
              article: h.article,
              timestamp: h.viewedAt,
            }))}
            isLoading={historyLoading}
            error={historyError}
            bookmarkedIds={bookmarkedIds}
            summaries={summaries}
            onRetry={loadHistory}
            onOpenArticle={handleOpenArticle}
            onToggleBookmark={handleToggleBookmark}
            onSummarize={handleSummarize}
            onGoDiscover={() => setActiveView("discover")}
          />
        </main>
      )}

      <ReadingModal
        article={selectedArticle}
        isBookmarked={
          selectedArticle ? bookmarkedIds.has(selectedArticle.id) : false
        }
        isInHistory={selectedArticle ? historyIds.has(selectedArticle.id) : false}
        onClose={() => setSelectedArticle(null)}
        onToggleBookmark={handleToggleBookmark}
        onAddToHistory={(art) => handleAddToHistory(art, false)}
      />

      {toast && (
        <div className="fixed right-4 bottom-4 z-50 flex items-center gap-2 rounded-xl border border-stone-200 bg-slate-900 px-4 py-2.5 text-xs font-medium text-white shadow-lg">
          {toast.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          ) : (
            <AlertCircle className="h-4 w-4 text-rose-400" />
          )}
          <span>{toast.message}</span>
        </div>
      )}
    </div>
  );
}

export default App;
