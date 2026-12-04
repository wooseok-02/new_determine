"""GNews 원본 기사를 공통 News 객체로 변환한다."""

import logging

from pydantic import ValidationError

from taegu.core.config import NewsCategory
from taegu.schemas.news import News, _parse_category

logger = logging.getLogger(__name__)


class NewsNormalizationError(Exception):
    """뉴스 데이터 정규화 과정에서 발생하는 오류."""


def _required(data: dict, key: str, prefix: str = "") -> object:
    if key not in data:
        raise NewsNormalizationError(f"{prefix}{key} 필드가 누락되었습니다.")
    return data[key]


def normalize_article(
    article: dict,
    category: str | NewsCategory,
) -> News:
    """GNews 기사에 수집 요청 카테고리를 붙여 News 객체를 반환한다.

    기사 데이터가 잘못되면 NewsNormalizationError를, 카테고리가
    지원되지 않으면 ValueError를 발생시킨다.
    """
    if not isinstance(article, dict):
        raise NewsNormalizationError("article은 dictionary여야 합니다.")
    category = _parse_category(category)

    source = _required(article, "source")
    if not isinstance(source, dict):
        raise NewsNormalizationError("source는 dictionary여야 합니다.")

    fields = {
        "news_id": _required(article, "id"),
        "category": category,
        "title": _required(article, "title"),
        "content": _required(article, "content"),
        "source_id": _required(source, "id", "source."),
        "source": _required(source, "name", "source."),
        "published_at": _required(article, "publishedAt"),
        "url": _required(article, "url"),
    }
    try:
        return News.model_validate(fields)
    except ValidationError as error:
        # 필드명과 검증 이유만 남기고 원본 입력과 예외 문맥을 제외한다.
        failures = error.errors(
            include_input=False, include_context=False, include_url=False
        )

    details = []
    for failure in failures:
        field = ".".join(map(str, failure["loc"]))
        details.append(f"{field} ({failure['msg']})")
    raise NewsNormalizationError(", ".join(details))


def normalize_articles(
    articles: list[dict],
    category: str | NewsCategory,
) -> list[News]:
    """정규화에 성공한 기사를 원본 순서대로 반환한다."""
    if not isinstance(articles, list):
        raise ValueError("articles는 list여야 합니다.")
    category = _parse_category(category)

    normalized = []
    for index, article in enumerate(articles):
        try:
            normalized.append(normalize_article(article, category))
        except NewsNormalizationError as error:
            logger.warning("기사 인덱스 %d 정규화 실패 (%s)", index, error)
    return normalized
