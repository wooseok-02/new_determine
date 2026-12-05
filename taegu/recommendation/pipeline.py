"""카테고리별 사건을 평가하고 대표 기사를 추천한다."""

from datetime import datetime
from itertools import combinations
from math import fsum

from taegu.core.config import (
    DEFAULT_COLLECT_LIMIT,
    DEFAULT_TOP_K,
    NewsCategory,
)
from taegu.recommendation.clustering import cluster_news, cosine_similarity
from taegu.recommendation.collector import collect_news
from taegu.recommendation.embedding import embed_news
from taegu.recommendation.filter import filter_news
from taegu.recommendation.normalizer import normalize_articles
from taegu.recommendation.scoring import score_clusters
from taegu.schemas.news import News, _parse_category


def _representative(
    cluster: list[News], embeddings_by_id: dict[str, list[float]]
) -> News:
    if len(cluster) == 1:
        return cluster[0]

    vectors = [embeddings_by_id[news.news_id] for news in cluster]
    similarities: list[list[float]] = [[] for _ in cluster]
    for left, right in combinations(range(len(cluster)), 2):
        similarity = cosine_similarity(vectors[left], vectors[right])
        similarities[left].append(similarity)
        similarities[right].append(similarity)

    averages = [fsum(values) / len(values) for values in similarities]
    # max는 키가 같으면 A-07이 유지한 입력 순서에서 첫 기사를 선택한다.
    index = max(
        range(len(cluster)),
        key=lambda index: (averages[index], cluster[index].published_at),
    )
    return cluster[index]


def recommend_news(
    category: str | NewsCategory,
    start_at: datetime,
    end_at: datetime,
    limit: int = DEFAULT_COLLECT_LIMIT,
    top_k: int = DEFAULT_TOP_K,
) -> list[News]:
    """단일 카테고리에서 중요도가 높은 사건의 대표 기사를 반환한다."""
    if type(top_k) is not int or top_k <= 0:
        raise ValueError("top_k는 양의 정수여야 합니다.")
    category = _parse_category(category)
    raw_articles = collect_news(category.value, start_at, end_at, limit)
    articles = normalize_articles(raw_articles, category)
    filtered = filter_news(articles, category, start_at, end_at)
    if not filtered:
        return []

    embeddings = embed_news(filtered)
    clusters = cluster_news(filtered, embeddings)
    scores = score_clusters(clusters, start_at, end_at)
    ranked = sorted(
        zip(clusters, scores, strict=True),
        key=lambda item: (
            item[1], max(news.published_at for news in item[0])
        ),
        reverse=True,
    )

    embeddings_by_id = {
        news.news_id: vector
        for news, vector in zip(filtered, embeddings, strict=True)
    }
    return [
        _representative(cluster, embeddings_by_id)
        for cluster, _ in ranked[:min(top_k, DEFAULT_TOP_K)]
    ]


def recommend_categories(
    categories: list[str | NewsCategory],
    start_at: datetime,
    end_at: datetime,
) -> list[News]:
    """선택 순서대로 카테고리별 추천을 합치고 중복 선택은 한 번 처리한다."""
    if not isinstance(categories, list):
        raise ValueError("categories는 카테고리 리스트여야 합니다.")
    selected = dict.fromkeys(_parse_category(value) for value in categories)
    recommendations = []
    for category in selected:
        recommendations.extend(recommend_news(category, start_at, end_at))
    return recommendations
