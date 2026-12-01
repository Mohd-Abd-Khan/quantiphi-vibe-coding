# PulseWire — Personalized News Aggregator

PulseWire is a full-stack editorial news aggregation platform built with **React, Vite, Tailwind CSS, FastAPI, and MongoDB**. It consolidates live headlines from external news APIs (GNews or NewsAPI) into a clean, distraction-free reading experience with infinite scrolling, category filtering, persistent bookmarks and reading history, backend 3-bullet summarization, and two simulated AI chatbot features.

---

## Features

- **Main News Feed & Infinite Scrolling**: Responsive editorial cards displaying thumbnails (with graceful fallbacks), source name, published timestamp, category badge, and description. Automatically loads subsequent pages via `IntersectionObserver` while preventing duplicate articles.
- **Sticky Category Navigation**: Filter headlines across **Tech**, **Finance**, **Global**, and **Sports**, resetting pagination cleanly on category switch.
- **Distraction-Free Reading Mode**: Clean modal view showing headline, author, timestamp, hero image, available content, explicit notice when the external API only supplies a preview, external link to the original publisher, and Bookmark / Add to History actions.
- **Backend 3-Bullet Summarization**: Each article card features a **Summarize** button that requests a backend-generated, strictly 3-bullet extractive summary and caches it client-side to avoid redundant requests.
- **MongoDB Persistence**: Stores user-specific `bookmarks` and `reading_history` documents for a documented demo identity (`DEMO_USER_ID`), preventing duplicate bookmarks and updating history timestamps on revisit.
- **Feature 1 — Ask This Article**: Embedded Q&A panel inside the Reading Modal where users can ask questions (*main point*, *important findings*, *simple explanation*, *possible implications*, or custom questions) grounded strictly in the article context via simulated backend NLP.
- **Feature 2 — Conversational News Discovery**: Natural-language discovery bar (e.g., *"Find recent artificial intelligence news"*, *"Show me global financial market updates"*) that interprets intent into category/keyword search parameters on the backend and renders matching stories using the standard card grid.

---

## Technology Stack

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, Lucide Icons
- **Backend**: Python 3.13, FastAPI, Uvicorn, HTTPX, Pydantic
- **Database**: MongoDB (`pymongo`)
- **External News APIs**: GNews API v4 or NewsAPI v2 (selectable via environment variables)
- **Testing**: `pytest` + `mongomock` (backend), `tsc -b && vite build` (frontend)

---

## Architecture

```
quantiphi-vibe-coding/
├── backend/
│   ├── app/
│   │   ├── main.py                     # FastAPI entrypoint, CORS, global error handler, /api/health
│   │   ├── config.py                   # Environment configuration loader
│   │   ├── database.py                 # MongoDB client, fast-fail health checks, unique indexes
│   │   ├── models.py                   # Pydantic request/response and normalized Article schemas
│   │   ├── routers/
│   │   │   ├── news.py                 # /api/news, /api/news/{id}, /api/news/{id}/summarize
│   │   │   ├── user_data.py            # /api/bookmarks, /api/history
│   │   │   └── chat.py                 # /api/chat/article, /api/chat/discover
│   │   └── services/
│   │       ├── news_provider.py        # GNews & NewsAPI integration, normalization, deduplication, TTL cache
│   │       ├── article_resolver.py     # Resolves articles from server cache/DB and sanitizes fallback data
│   │       ├── summarizer.py           # Rule-based extractive 3-bullet summarizer (simulated AI)
│   │       └── chat_service.py         # Context-grounded Q&A + natural-language discovery interpreter
│   ├── tests/
│   │   └── test_api.py                 # Integration tests for all API endpoints & failure modes
│   ├── .env.example
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── api/client.ts               # Typed REST client for backend endpoints
    │   ├── components/
    │   │   ├── Header.tsx              # Navigation (Discover, Bookmarks, Reading History) + status pills
    │   │   ├── CategoryBar.tsx         # Sticky Tech / Finance / Global / Sports bar
    │   │   ├── DiscoveryChat.tsx       # Conversational News Discovery bar
    │   │   ├── ArticleCard.tsx         # Card UI + expandable 3-bullet summary
    │   │   ├── ArticleSkeleton.tsx     # Loading skeleton state
    │   │   ├── ReadingModal.tsx        # Reading mode modal + Bookmark/History actions
    │   │   ├── ArticleChatbot.tsx      # Ask This Article chat interface
    │   │   └── SavedView.tsx           # Bookmarks & Reading History views
    │   ├── hooks/useInfiniteScroll.ts  # IntersectionObserver pagination hook
    │   ├── types/news.ts               # Shared TypeScript interfaces
    │   └── App.tsx                     # Root application state and views
    ├── .env.example
    └── package.json
```

---

## Installation Instructions

### Prerequisites
- Python 3.11+ (tested on Python 3.13)
- Node.js 20+ and npm
- MongoDB (local instance, Docker container, or MongoDB Atlas URI)
- A free API key from [GNews](https://gnews.io/) or [NewsAPI](https://newsapi.org/)

### 1. Clone the repository
```bash
git clone https://github.com/Mohd-Abd-Khan/quantiphi-vibe-coding.git
cd quantiphi-vibe-coding
```

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Create `backend/.env` from `backend/.env.example`:
```bash
cp .env.example .env
```

### 3. Frontend Setup
```bash
cd ../frontend
npm install
cp .env.example .env
```

---

## Environment Variables

Configure these in `backend/.env` (never commit `.env` files):

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `NEWS_PROVIDER` | No | `auto` | `auto`, `gnews`, or `newsapi` |
| `GNEWS_API_KEY` | Yes (if using GNews) | — | API key from gnews.io |
| `NEWS_API_KEY` | Yes (if using NewsAPI) | — | API key from newsapi.org |
| `MONGODB_URI` | Yes | `mongodb://localhost:27017` | MongoDB connection string |
| `MONGODB_DB_NAME` | No | `news_aggregator` | MongoDB database name |
| `DEMO_USER_ID` | No | `demo-user-01` | Demo user identifier for persisted bookmarks and history |
| `CORS_ORIGINS` | No | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |

Frontend (`frontend/.env`):

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend API base URL (leave blank in dev to use Vite `/api` proxy) |

---

## Running the Application

### Backend Startup Command
From `backend/` (with `.venv` activated, or invoking `.venv` directly):
```powershell
# Windows PowerShell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
```bash
# macOS / Linux (with .venv activated)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
API docs are available at `http://localhost:8000/docs`.

### Frontend Startup Command
From `frontend/`:
```bash
npm run dev
```
Open `http://localhost:5173` in your browser.

### Running Tests
Backend integration tests (`pytest` with `mongomock` and mocked upstream HTTP responses):
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

Frontend typecheck & production build:
```bash
cd frontend
npm run build
```

---

## API Endpoint Documentation

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Returns service health, MongoDB status, and active news provider status. |
| `GET` | `/api/news?category=Tech&page=1&limit=9` | Fetches and normalizes paginated articles for `Tech`, `Finance`, `Global`, or `Sports`. |
| `GET` | `/api/news/{id}` | Returns normalized details for an article from cache or persisted records. |
| `POST` | `/api/news/{id}/summarize` | Generates a simulated AI summary with **exactly 3 bullet points**. |
| `GET` | `/api/bookmarks` | Lists saved bookmarks for the demo user sorted by most recently saved. |
| `POST` | `/api/bookmarks` | Saves an article bookmark (prevents duplicates per user). |
| `DELETE` | `/api/bookmarks/{id}` | Removes a saved bookmark by article ID. |
| `GET` | `/api/history` | Lists reading history for the demo user sorted by most recently viewed. |
| `POST` | `/api/history` | Records or refreshes an article's `viewedAt` timestamp in reading history. |
| `POST` | `/api/chat/article` | **Feature 1**: Answers a user question grounded in the selected article's context. |
| `POST` | `/api/chat/discover` | **Feature 2**: Interprets natural-language search intent and retrieves matching articles. |

---

## Known Limitations

- **External API Content Truncation**: Free-tier GNews and NewsAPI endpoints truncate full article bodies (`[+N chars]`). Reading Mode explicitly indicates when only a preview is available and links to the original publisher.
- **Simulated AI Processing**: Both the 3-bullet summarizer and the two chatbot features (**Ask This Article** and **Conversational News Discovery**) use deterministic backend NLP/extractive heuristics rather than a hosted LLM. Responses are clearly labeled as simulated AI.
- **Demo User Identity**: Persistence uses a single configurable `DEMO_USER_ID` instead of full OAuth/JWT authentication, scoped for a 90-minute assessment.
- **Live Runtime Prerequisites**: Live news fetching requires a valid `GNEWS_API_KEY` or `NEWS_API_KEY`, and persistent bookmarks/history require a reachable MongoDB instance. When either is unavailable, the backend returns structured `503`/`502` errors and the frontend displays actionable retry/error states.
