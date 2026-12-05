"""수집된 사건별 보도량, 언론사 다양성, 최신성을 점수로 계산한다."""

from datetime import datetime

from taegu.core.config import (
    ARTICLE_COUNT_WEIGHT,
    RECENCY_WEIGHT,
    SOURCE_COUNT_WEIGHT,
)
from taegu.recommendation.collector import _as_utc
from taegu.schemas.news import News


def score_clusters(
    clusters: list[list[News]],
    start_at: datetime,
    end_at: datetime,
) -> list[float]:
    """같은 수집 표본에 속한 군집별 중요도를 입력 순서대로 반환한다."""
    start_at = _as_utc(start_at, "start_at")
    end_at = _as_utc(end_at, "end_at")
    if start_at >= end_at:
        raise ValueError("시작 시각은 종료 시각보다 빨라야 합니다.")
    if not isinstance(clusters, list):
        raise ValueError("clusters는 군집 리스트여야 합니다.")
    if not clusters:
        return []
    if any(not isinstance(group, list) or not group for group in clusters):
        raise ValueError("각 군집은 기사가 있는 리스트여야 합니다.")

    article_counts = [len(cluster) for cluster in clusters]
    source_counts = [
        len({news.source_id for news in group}) for group in clusters
    ]
    max_articles = max(article_counts)
    max_sources = max(source_counts)
    duration = (end_at - start_at).total_seconds()

    scores = []
    for cluster, article_count, source_count in zip(
        clusters, article_counts, source_counts, strict=True
    ):
        latest_at = max(news.published_at for news in cluster)
        elapsed = (latest_at - start_at).total_seconds()
        recency = max(0.0, min(1.0, elapsed / duration))
        score = (
            ARTICLE_COUNT_WEIGHT * (article_count / max_articles)
            + SOURCE_COUNT_WEIGHT * (source_count / max_sources)
            + RECENCY_WEIGHT * recency
        )
        scores.append(score)
    return scores
