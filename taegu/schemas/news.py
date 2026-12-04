"""뉴스 추천과 검증에서 공유하는 기사 스키마."""

import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, field_validator

from taegu.core.config import NewsCategory

_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.ASCII)


def _parse_category(value: object) -> NewsCategory:
    if isinstance(value, str):
        try:
            return NewsCategory(value)
        except ValueError:
            pass
    raise ValueError("category에는 지원하는 뉴스 카테고리가 필요합니다.")


class News(BaseModel):
    """정규화된 뉴스 기사 한 건."""

    model_config = ConfigDict(strict=True, hide_input_in_errors=True)

    news_id: str
    category: NewsCategory
    title: str
    content: str
    source_id: str
    source: str
    published_at: datetime
    url: str

    _validate_category = field_validator("category", mode="before")(
        _parse_category
    )

    @field_validator(
        "news_id", "title", "content", "source_id", "source", "url"
    )
    @classmethod
    def _require_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("비어 있거나 공백만 포함한 문자열은 허용되지 않습니다.")
        return value

    @field_validator("published_at", mode="before")
    @classmethod
    def _to_utc(cls, value: object) -> datetime:
        if isinstance(value, str):
            if value.endswith("Z"):
                value = value[:-1] + "+00:00"
            try:
                value = datetime.fromisoformat(value)
            except ValueError:
                raise ValueError("ISO 8601 날짜 형식이 필요합니다.") from None
        if not isinstance(value, datetime):
            raise ValueError(
                "ISO 8601 문자열 또는 datetime 객체가 필요합니다."
            )

        try:
            if value.utcoffset() is not None:
                return value.astimezone(timezone.utc)
        except (OverflowError, TypeError, ValueError):
            raise ValueError("발행 시각을 UTC로 변환할 수 없습니다.") from None
        raise ValueError("발행 시각에 시간대 정보가 필요합니다.")

    @field_validator("url")
    @classmethod
    def _validate_url(cls, value: str) -> str:
        message = "유효한 호스트가 있는 HTTP 또는 HTTPS URL이 필요합니다."
        if any(
            char.isspace() or ord(char) < 32 or char in "\\\x7f"
            for char in value
        ):
            raise ValueError(message)

        # 원문 주소의 호스트를 검사한 뒤 파싱된 값을 버리고 문자열을 보존한다.
        try:
            input_host = urlsplit(value).hostname
            host = AnyHttpUrl(value).host
        except ValueError:
            raise ValueError(message) from None
        if not input_host or not host:
            raise ValueError(message)

        if not host.startswith("["):
            domain = host.lower().removesuffix(".")
            if len(domain) > 253 or not all(
                _HOST_LABEL.fullmatch(label) for label in domain.split(".")
            ):
                raise ValueError(message)
        return value
