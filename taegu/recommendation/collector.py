"""GNews Top Headlines에서 원본 기사를 수집한다."""

import logging
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests

from taegu.core.config import (
    DEFAULT_COLLECT_LIMIT,
    GNEWS_API_KEY,
    GNEWS_TOP_HEADLINES_URL,
    MAX_ARTICLES_PER_REQUEST,
    NEWS_COUNTRY,
    NEWS_LANGUAGE,
    REQUEST_TIMEOUT,
    NewsCategory,
)


class NewsCollectionError(Exception):
    """뉴스 수집 과정에서 발생하는 오류."""


def _as_utc(value: datetime, name: str) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError(f"{name}은 datetime 객체여야 합니다.")

    try:
        if value.utcoffset() is not None:
            return value.astimezone(timezone.utc)
    except (OverflowError, TypeError, ValueError):
        raise ValueError(f"{name}을 UTC로 변환할 수 없습니다.") from None

    raise ValueError(f"{name}에는 시간대 정보가 필요합니다.")


def _request_headlines(params: dict[str, str | int]) -> requests.Response:
    connection_logger = logging.getLogger("urllib3.connectionpool")
    request_path = urlsplit(GNEWS_TOP_HEADLINES_URL).path

    def exclude_key_from_logs(record: logging.LogRecord) -> bool:
        message = record.getMessage()
        return not (f"{request_path}?" in message and "apikey=" in message)

    # urllib3 디버그 로그가 쿼리 문자열에 포함된 키를 기록하지 않도록 한다.
    connection_logger.addFilter(exclude_key_from_logs)
    try:
        return requests.get(
            GNEWS_TOP_HEADLINES_URL,
            params=params,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
    except requests.exceptions.Timeout:
        error_message = "GNews API 요청 시간이 초과되었습니다."
    except requests.exceptions.ConnectionError:
        error_message = "GNews API에 네트워크로 연결할 수 없습니다."
    except requests.exceptions.RequestException:
        error_message = "GNews API 요청에 실패했습니다."
    finally:
        connection_logger.removeFilter(exclude_key_from_logs)

    # 원본 requests 예외에는 API 키가 포함된 URL이 있을 수 있다.
    raise NewsCollectionError(error_message)


def collect_news(
    category: str,
    start_at: datetime,
    end_at: datetime,
    limit: int = DEFAULT_COLLECT_LIMIT,
) -> list[dict]:
    """지정한 카테고리와 기간의 원본 기사 목록을 반환한다.

    기사가 없으면 빈 리스트를 반환한다. 입력이 잘못되면 ValueError,
    API 요청 또는 응답 검증에 실패하면 NewsCollectionError를 발생시킨다.
    """
    if not GNEWS_API_KEY or not GNEWS_API_KEY.strip():
        raise NewsCollectionError("GNEWS_API_KEY가 설정되지 않았습니다.")

    try:
        category = NewsCategory(category).value
    except ValueError:
        raise ValueError("지원하지 않는 뉴스 카테고리입니다.") from None

    if (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= MAX_ARTICLES_PER_REQUEST
    ):
        raise ValueError(
            f"limit은 1 이상 {MAX_ARTICLES_PER_REQUEST} 이하의 정수여야 합니다."
        )

    # 서로 다른 시간대와 일광 절약 시간 전환을 실제 시각 기준으로 비교한다.
    start_at = _as_utc(start_at, "start_at")
    end_at = _as_utc(end_at, "end_at")
    if start_at >= end_at:
        raise ValueError("시작 시각은 종료 시각보다 빨라야 합니다.")

    params = {
        "apikey": GNEWS_API_KEY,
        "category": category,
        "lang": NEWS_LANGUAGE,
        "country": NEWS_COUNTRY,
        "max": limit,
        "from": start_at.isoformat(),
        "to": end_at.isoformat(),
    }
    response = _request_headlines(params)
    if response.status_code != 200:
        raise NewsCollectionError(
            f"GNews API 응답 오류 (HTTP {response.status_code})."
        )

    try:
        data = response.json()
    except ValueError:
        raise NewsCollectionError("GNews 응답을 JSON으로 해석할 수 없습니다.") from None

    # 빈 리스트는 정상 응답이며, 누락이나 형식 오류는 별도로 처리한다.
    if not isinstance(data, dict):
        raise NewsCollectionError("GNews 응답 JSON은 객체여야 합니다.")
    if "articles" not in data:
        raise NewsCollectionError("GNews 응답에 articles 필드가 없습니다.")

    articles = data["articles"]
    if not isinstance(articles, list) or not all(
        isinstance(article, dict) for article in articles
    ):
        raise NewsCollectionError("GNews의 articles는 기사 객체의 리스트여야 합니다.")

    return articles
