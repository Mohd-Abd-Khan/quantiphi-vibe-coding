from __future__ import annotations

import re

from ..models import Article

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "for", "from", "had", "has", "have", "he", "her", "his", "in", "into",
    "is", "it", "its", "more", "most", "new", "not", "of", "on", "or", "our",
    "out", "over", "said", "says", "she", "so", "some", "such", "than", "that",
    "the", "their", "them", "then", "there", "these", "they", "this", "to",
    "up", "was", "we", "were", "what", "when", "where", "which", "who", "will",
    "with", "would", "you", "your",
}

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
WORD_RE = re.compile(r"[a-zA-Z0-9']+")
TRUNCATION_RE = re.compile(r"\s*\[\+?\d+\s*chars\]\s*$", re.IGNORECASE)


def _tokenize(text: str) -> set[str]:
    return {
        w.lower()
        for w in WORD_RE.findall(text)
        if len(w) > 2 and w.lower() not in STOPWORDS
    }


def _truncate_clean(sentence: str, max_len: int = 190) -> str:
    cleaned = re.sub(r"\s+", " ", sentence).strip()
    if len(cleaned) <= max_len:
        return cleaned
    cut = cleaned[: max_len - 1].rsplit(" ", 1)[0].rstrip(",;:")
    return f"{cut}..."


def _split_sentences(text: str) -> list[str]:
    cleaned = TRUNCATION_RE.sub("", text or "").strip()
    if not cleaned:
        return []
    parts = [p.strip() for p in SENTENCE_SPLIT_RE.split(cleaned) if p.strip()]
    return [p for p in parts if len(WORD_RE.findall(p)) >= 4]


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def generate_three_bullet_summary(article: Article) -> list[str]:
    """
    Generate exactly 3 concise bullet points from the article's title,
    description, and available content using extractive sentence scoring.
    """
    headline_tokens = _tokenize(article.title)
    candidate_sentences: list[str] = []

    for block in (article.description, article.content):
        for sent in _split_sentences(block):
            candidate_sentences.append(sent)

    # Deduplicate overlapping sentences while keeping order
    unique_candidates: list[tuple[int, str, set[str]]] = []
    for idx, sent in enumerate(candidate_sentences):
        tokens = _tokenize(sent)
        if any(_jaccard(tokens, existing_tokens) > 0.65 for _, _, existing_tokens in unique_candidates):
            continue
        unique_candidates.append((idx, sent, tokens))

    scored: list[tuple[float, int, str]] = []
    for idx, sent, tokens in unique_candidates:
        overlap = len(tokens & headline_tokens)
        has_numbers = 1.2 if re.search(r"\b\d+(?:[.,]\d+)?%?\b", sent) else 0.0
        position_bonus = max(0.0, 1.5 - idx * 0.25)
        length_penalty = 0.0 if 7 <= len(WORD_RE.findall(sent)) <= 32 else -0.4
        score = overlap * 1.4 + has_numbers + position_bonus + length_penalty
        scored.append((score, idx, sent))

    scored.sort(key=lambda item: (-item[0], item[1]))
    chosen = sorted(scored[:3], key=lambda item: item[1])
    bullets = [_truncate_clean(item[2]) for item in chosen]

    # Deterministic grounded fallbacks if the source snippet has fewer than 3 sentences
    fallbacks = [
        _truncate_clean(f"Core story: {article.title}"),
        _truncate_clean(
            f"Reported by {article.source} under {article.category} coverage ({article.publishedAt[:10]})."
        ),
        (
            "Full reporting and extended details are hosted directly at the original publisher link."
            if not article.hasFullContent
            else f"Published by {article.author or article.source} with full text available in reading view."
        ),
    ]

    for fb in fallbacks:
        if len(bullets) >= 3:
            break
        fb_tokens = _tokenize(fb)
        if not any(_jaccard(fb_tokens, _tokenize(b)) > 0.75 for b in bullets):
            bullets.append(fb)

    while len(bullets) < 3:
        bullets.append(f"Source: {article.source} ({article.category}).")

    return bullets[:3]
