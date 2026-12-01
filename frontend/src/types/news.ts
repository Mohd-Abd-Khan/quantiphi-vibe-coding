export type NewsCategory = "Tech" | "Finance" | "Global" | "Sports";

export type AppView = "discover" | "bookmarks" | "history";

export interface Article {
  id: string;
  title: string;
  description: string;
  content: string;
  imageUrl: string | null;
  source: string;
  author: string;
  publishedAt: string;
  category: string;
  url: string;
  hasFullContent?: boolean;
}

export interface PaginatedNewsResponse {
  articles: Article[];
  page: number;
  limit: number;
  totalResults: number;
  hasMore: boolean;
  category: string;
  provider: string;
}

export interface SummarizeResponse {
  articleId: string;
  bullets: [string, string, string];
  mode: string;
  disclaimer: string;
}

export interface SavedBookmark {
  userId: string;
  articleId: string;
  article: Article;
  savedAt: string;
}

export interface HistoryEntry {
  userId: string;
  articleId: string;
  article: Article;
  viewedAt: string;
}

export interface ArticleChatResponse {
  articleId: string;
  question: string;
  answer: string;
  mode: string;
  disclaimer: string;
}

export interface DiscoverChatResponse {
  query: string;
  interpretedCategory: string | null;
  extractedKeywords: string[];
  searchQueryUsed: string;
  explanation: string;
  articles: Article[];
  totalResults: number;
  provider: string;
  mode: string;
}

export interface HealthResponse {
  status: string;
  database: {
    status: string;
    detail?: string;
  };
  newsProvider: {
    status: string;
    provider?: string;
    detail?: string;
  };
  demoUserId: string;
}
