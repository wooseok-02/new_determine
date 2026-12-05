"""Adapt the teammate's collected articles to the verification service."""

from datetime import datetime, timedelta, timezone

from schemas.news import News
from services.store import MemoryStore


def collect_recent_news(
    category: str,
    store: MemoryStore,
    *,
    now: datetime | None = None,
    limit: int = 10,
) -> int:
    from taegu.recommendation.collector import collect_news
    from taegu.recommendation.normalizer import normalize_articles

    now = now or datetime.now(timezone.utc)
    raw = collect_news(category, now - timedelta(days=1), now, limit=limit)
    normalized = normalize_articles(raw, category)
    for article in normalized:
        store.save_news(News.model_validate(article.model_dump(mode="json")))
    return len(normalized)
