"""뉴스 수집과 추천에 사용하는 공통 설정."""

import os
from enum import Enum
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

GNEWS_API_KEY = os.getenv("GNEWS_API_KEY")
GNEWS_BASE_URL = "https://gnews.io/api/v4"
GNEWS_TOP_HEADLINES_URL = f"{GNEWS_BASE_URL}/top-headlines"

NEWS_LANGUAGE = "ko"
NEWS_COUNTRY = "kr"

DEFAULT_COLLECT_LIMIT = 10
MAX_ARTICLES_PER_REQUEST = 25
DEFAULT_TOP_K = 3
REQUEST_TIMEOUT = 15

OLLAMA_EMBED_URL = "http://localhost:11434/api/embed"
EMBEDDING_MODEL = "bge-m3:567m"
EMBEDDING_DIMENSION = 1024
EMBEDDING_NUM_CTX = 8192
EMBEDDING_TIMEOUT = 300
SIMILARITY_THRESHOLD = 0.75
ARTICLE_COUNT_WEIGHT = 0.4
SOURCE_COUNT_WEIGHT = 0.4
RECENCY_WEIGHT = 0.2


class NewsCategory(str, Enum):
    """수집을 지원하는 GNews 카테고리."""

    NATION = "nation"
    WORLD = "world"
    BUSINESS = "business"
    TECHNOLOGY = "technology"
    SPORTS = "sports"
    SCIENCE = "science"


CATEGORY_LABELS = {
    NewsCategory.NATION: "국내",
    NewsCategory.WORLD: "세계",
    NewsCategory.BUSINESS: "경제",
    NewsCategory.TECHNOLOGY: "기술",
    NewsCategory.SPORTS: "스포츠",
    NewsCategory.SCIENCE: "과학",
}
