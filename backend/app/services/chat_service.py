from __future__ import annotations

import re
from typing import Optional

from ..models import Article
from .news_provider import normalize_category
from .summarizer import STOPWORDS, _split_sentences, _tokenize, generate_three_bullet_summary

CATEGORY_IMPLICATION_CONTEXT = {
    "Tech": "developments in technology often affect product roadmaps, developer ecosystems, security posture, or regulatory scrutiny",
    "Finance": "market and financial updates can influence investor sentiment, borrowing conditions, corporate valuations, and sector outlook",
    "Global": "international developments may carry diplomatic, policy, supply-chain, or public-interest ripple effects",
    "Sports": "sports developments typically impact team standings, player availability, tournament momentum, and upcoming fixtures",
}

FILLER_WORDS = STOPWORDS | {
    "find", "show", "give", "get", "me", "please", "recent", "latest", "current",
    "today", "todays", "news", "articles", "article", "stories", "story", "updates",
    "update", "about", "around", "regarding", "related", "tell", "search", "look",
    "looking", "happening", "going", "top", "best", "headlines", "headline",
}

CATEGORY_KEYWORDS: dict[str, set[str]] = {
    "Tech": {
        "tech", "technology", "ai", "artificial", "intelligence", "ml", "machine",
        "learning", "llm", "software", "hardware", "chip", "chips", "semiconductor",
        "cloud", "cybersecurity", "security", "startup", "startups", "apple", "google",
        "microsoft", "nvidia", "openai", "robotics", "computing", "app", "digital",
    },
    "Finance": {
        "finance", "financial", "market", "markets", "stock", "stocks", "economy",
        "economic", "inflation", "interest", "rate", "rates", "fed", "bank", "banking",
        "crypto", "bitcoin", "earnings", "revenue", "ipo", "investment", "investor",
        "trade", "trading", "bond", "currency", "gdp", "recession", "wall",
    },
    "Sports": {
        "sports", "sport", "football", "soccer", "cricket", "nba", "nfl", "tennis",
        "golf", "olympics", "championship", "league", "tournament", "match", "game",
        "player", "coach", "team", "goal", "world", "cup", "f1", "racing", "athlete",
    },
    "Global": {
        "global", "world", "international", "geopolitics", "diplomacy", "election",
        "elections", "government", "climate", "energy", "summit", "treaty", "un",
        "europe", "asia", "policy", "conflict", "humanitarian",
    },
}


def answer_article_question(article: Article, question: str) -> str:
    """
    Simulated context-grounded Q&A running strictly on the backend.
    Answers are grounded solely in the article's title, description, content, and metadata.
    """
    q_lower = question.lower().strip()
    bullets = generate_three_bullet_summary(article)
    all_sentences = _split_sentences(f"{article.description} {article.content}")

    # 1. Simple explanation intent
    if any(k in q_lower for k in ("simple", "eli5", "plain", "easy", "beginner", "layman")):
        lead = bullets[0]
        extra = f" In brief, {bullets[1]}" if len(bullets) > 1 else ""
        note = (
            ""
            if article.hasFullContent
            else f" (Note: Only the publisher preview from {article.source} is available here.)"
        )
        return (
            f"In plain terms, this {article.category} report from {article.source} is about: "
            f"{article.title}. {lead}{extra}{note}"
        )

    # 2. Main point / summary intent
    if any(k in q_lower for k in ("main point", "gist", "about", "summarize", "summary", "takeaway", "key point")):
        return (
            f"The main point of \"{article.title}\" ({article.source}):\n"
            f"• {bullets[0]}\n"
            f"• {bullets[1]}\n"
            f"• {bullets[2]}"
        )

    # 3. Important findings / data / facts intent
    if any(k in q_lower for k in ("finding", "fact", "detail", "data", "number", "stat", "highlight", "important")):
        numeric_sents = [s for s in all_sentences if re.search(r"\b\d+(?:[.,]\d+)?%?\b", s)]
        if numeric_sents:
            selected = numeric_sents[:2]
            joined = " ".join(selected)
            return f"Key details highlighted in the available text: {joined}"
        return (
            f"Based on the available {article.source} text, the key takeaways are: "
            f"{bullets[0]} {bullets[1]}"
            + ("" if article.hasFullContent else " Detailed figures may appear only in the full article at the source.")
        )

    # 4. Implications / why it matters intent
    if any(k in q_lower for k in ("implication", "impact", "matter", "effect", "consequence", "future", "mean for")):
        ctx = CATEGORY_IMPLICATION_CONTEXT.get(
            article.category,
            "events in this area can influence stakeholders and ongoing policy or industry decisions",
        )
        return (
            f"Grounded in the article's focus (\"{article.title}\"): {bullets[0]} "
            f"More broadly within {article.category}, {ctx}. "
            + (
                "The preview snippet does not list explicit forecasts beyond this; check the original source for deeper analysis."
                if not article.hasFullContent
                else ""
            )
        ).strip()

    # 5. Metadata questions (source, author, date)
    if any(k in q_lower for k in ("who wrote", "author", "publisher", "source", "when was", "published")):
        return (
            f"This {article.category} article was published by {article.source} "
            f"(Author: {article.author}) on {article.publishedAt}."
        )

    # 6. General keyword-overlap retrieval over article sentences
    q_tokens = _tokenize(question)
    best_sent: Optional[str] = None
    best_score = 0
    for sent in all_sentences:
        score = len(q_tokens & _tokenize(sent))
        if score > best_score:
            best_score = score
            best_sent = sent

    if best_sent and best_score >= 1:
        return (
            f"From the article text: \"{best_sent}\""
            + ("" if article.hasFullContent else f" (Full context is available at {article.source}.)")
        )

    return (
        f"The available preview for \"{article.title}\" from {article.source} does not directly "
        f"mention details about \"{question}\". Here is what the snippet covers: {bullets[0]} "
        "Please open the original article link for the complete text."
    )


def interpret_discovery_query(raw_query: str) -> dict[str, object]:
    """
    Converts a natural-language request into structured search parameters:
    interpretedCategory, extractedKeywords, searchQueryUsed, and explanation.
    """
    cleaned = re.sub(r"[^\w\s-]", " ", raw_query).strip()
    tokens = [t.lower() for t in cleaned.split() if t.strip()]

    # Score categories
    cat_scores: dict[str, int] = {cat: 0 for cat in CATEGORY_KEYWORDS}
    for token in tokens:
        for cat, kw_set in CATEGORY_KEYWORDS.items():
            if token in kw_set:
                cat_scores[cat] += 1

    best_cat: Optional[str] = None
    max_score = max(cat_scores.values())
    if max_score > 0:
        # Deterministic priority order on tie
        for cat in ("Tech", "Finance", "Sports", "Global"):
            if cat_scores[cat] == max_score:
                best_cat = cat
                break

    # Extract meaningful keywords preserving order
    keywords: list[str] = []
    for token in tokens:
        if token in FILLER_WORDS or len(token) < 2:
            continue
        if token not in keywords:
            keywords.append(token)

    # Expand common abbreviations for stronger API recall
    expanded_terms: list[str] = []
    for kw in keywords:
        if kw == "ai":
            expanded_terms.append('"artificial intelligence" OR AI')
        elif kw == "ml":
            expanded_terms.append('"machine learning"')
        else:
            expanded_terms.append(kw)

    # Check if user only asked for a broad category without extra topic keywords
    pure_category_only = False
    if best_cat is not None:
        non_category_keywords = [
            kw for kw in keywords
            if kw not in {best_cat.lower(), "technology", "financial", "world", "sport"}
        ]
        if not non_category_keywords:
            pure_category_only = True

    search_query = " ".join(expanded_terms[:5]) if expanded_terms else cleaned
    category_label = best_cat or "Global"
    try:
        category_label = normalize_category(category_label)
    except ValueError:
        category_label = "Global"

    explanation_parts = []
    if best_cat:
        explanation_parts.append(f"Detected category: {best_cat}")
    if keywords:
        explanation_parts.append(f"Keywords: {', '.join(keywords[:5])}")
    else:
        explanation_parts.append(f"Using query: {cleaned}")

    return {
        "interpretedCategory": best_cat,
        "categoryLabel": category_label,
        "extractedKeywords": keywords[:6],
        "searchQueryUsed": search_query,
        "useCategoryHeadlines": pure_category_only,
        "explanation": " • ".join(explanation_parts),
    }
