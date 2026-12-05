"""정규화된 뉴스에 요청 조건과 중복 제거 규칙을 적용한다."""

import logging
from datetime import datetime

from taegu.core.config import NewsCategory
from taegu.recommendation.collector import _as_utc
from taegu.schemas.news import News, _parse_category

logger = logging.getLogger(__name__)


def filter_news(
    articles: list[News],
    category: str | NewsCategory,
    start_at: datetime,
    end_at: datetime,
) -> list[News]:
    """요청 카테고리와 [start_at, end_at)에 속한 고유 기사를 반환한다.

    동일 ID나 URL은 먼저 통과한 기사만 유지한다. 요청 조건이 잘못되면
    빈 배치에서도 ValueError가 발생한다.
    """
    if not isinstance(articles, list):
        raise ValueError("articles는 list여야 합니다.")
    category = _parse_category(category)
    start_at = _as_utc(start_at, "start_at")
    end_at = _as_utc(end_at, "end_at")
    if start_at >= end_at:
        raise ValueError("시작 시각은 종료 시각보다 빨라야 합니다.")

    filtered_articles: list[News] = []
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()

    for index, news in enumerate(articles):
        if news.category != category:
            logger.info("기사 인덱스 %d 제외 (카테고리 불일치)", index)
            continue
        if not start_at <= news.published_at < end_at:
            logger.info("기사 인덱스 %d 제외 (발행 기간 이탈)", index)
            continue
        if news.news_id in seen_ids:
            logger.info("기사 인덱스 %d 제외 (기사 ID 중복)", index)
            continue
        if news.url in seen_urls:
            logger.info("기사 인덱스 %d 제외 (원문 URL 중복)", index)
            continue

        # 이후 기사의 중복 판정에는 모든 조건을 통과한 기사만 사용한다.
        filtered_articles.append(news)
        seen_ids.add(news.news_id)
        seen_urls.add(news.url)

    return filtered_articles
