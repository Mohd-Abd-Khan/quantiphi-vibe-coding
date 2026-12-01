import type {
  Article,
  ArticleChatResponse,
  DiscoverChatResponse,
  HealthResponse,
  HistoryEntry,
  NewsCategory,
  PaginatedNewsResponse,
  SavedBookmark,
  SummarizeResponse,
} from "../types/news";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
      ...init,
    });
  } catch {
    throw new ApiError(
      "Unable to reach the backend server. Make sure the FastAPI server is running on port 8000.",
      0
    );
  }

  let data: Record<string, unknown> | null = null;
  try {
    data = (await response.json()) as Record<string, unknown>;
  } catch {
    data = null;
  }

  if (!response.ok) {
    const detail =
      data && typeof data.detail === "string"
        ? data.detail
        : `Request failed with status ${response.status}.`;
    throw new ApiError(detail, response.status);
  }

  return data as T;
}

export const newsApi = {
  getHealth: () => request<HealthResponse>("/api/health"),

  getNews: (category: NewsCategory, page = 1, limit = 9) =>
    request<PaginatedNewsResponse>(
      `/api/news?category=${encodeURIComponent(category)}&page=${page}&limit=${limit}`
    ),

  summarizeArticle: (article: Article) =>
    request<SummarizeResponse>(`/api/news/${encodeURIComponent(article.id)}/summarize`, {
      method: "POST",
      body: JSON.stringify({
        title: article.title,
        description: article.description,
        content: article.content,
      }),
    }),

  getBookmarks: () =>
    request<{ bookmarks: SavedBookmark[]; count: number; userId: string }>("/api/bookmarks"),

  addBookmark: (article: Article) =>
    request<{ message: string; alreadyExists: boolean; bookmark: SavedBookmark }>(
      "/api/bookmarks",
      {
        method: "POST",
        body: JSON.stringify({ articleId: article.id, article }),
      }
    ),

  removeBookmark: (articleId: string) =>
    request<{ message: string; articleId: string }>(
      `/api/bookmarks/${encodeURIComponent(articleId)}`,
      { method: "DELETE" }
    ),

  getHistory: () =>
    request<{ history: HistoryEntry[]; count: number; userId: string }>("/api/history"),

  addToHistory: (article: Article) =>
    request<{ message: string; entry: HistoryEntry }>("/api/history", {
      method: "POST",
      body: JSON.stringify({ articleId: article.id, article }),
    }),

  askArticle: (article: Article, question: string) =>
    request<ArticleChatResponse>("/api/chat/article", {
      method: "POST",
      body: JSON.stringify({
        articleId: article.id,
        question,
        articleContext: article,
      }),
    }),

  discoverNews: (query: string, page = 1, limit = 10) =>
    request<DiscoverChatResponse>("/api/chat/discover", {
      method: "POST",
      body: JSON.stringify({ query, page, limit }),
    }),
};
