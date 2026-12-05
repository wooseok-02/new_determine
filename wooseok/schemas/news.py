from datetime import datetime
from enum import Enum

from pydantic import BaseModel


class NewsCategory(str, Enum):
    """수집을 지원하는 GNews 카테고리."""

    NATION = "nation"
    WORLD = "world"
    BUSINESS = "business"
    TECHNOLOGY = "technology"
    SPORTS = "sports"
    SCIENCE = "science"


class News(BaseModel):
    news_id: str
    category: NewsCategory
    title: str
    content: str
    source_id: str
    source: str
    published_at: datetime
    url: str

