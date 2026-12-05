"""Server-process memory store for articles, verification results, and bookmarks."""

from functools import lru_cache
from threading import RLock

from schemas.news import News
from schemas.verification import NewsVerificationResult


class MemoryStore:
    def __init__(self) -> None:
        self._news: dict[str, News] = {}
        self._results: dict[str, NewsVerificationResult] = {}
        self._bookmarks: dict[str, None] = {}
        self._lock = RLock()

    def save_news(self, news: News) -> None:
        with self._lock:
            self._news[news.news_id] = news.model_copy(deep=True)

    def get_news(self, news_id: str) -> News | None:
        with self._lock:
            news = self._news.get(news_id)
            return news.model_copy(deep=True) if news else None

    def list_news(self) -> list[News]:
        with self._lock:
            return [news.model_copy(deep=True) for news in self._news.values()]

    def save_result(self, news_id: str, result: NewsVerificationResult) -> None:
        if result.news_id != news_id:
            raise ValueError("검증 결과의 뉴스 ID가 일치하지 않습니다.")
        with self._lock:
            if news_id not in self._news:
                raise KeyError(news_id)
            self._results[news_id] = result.model_copy(deep=True)

    def get_result(self, news_id: str) -> NewsVerificationResult | None:
        with self._lock:
            result = self._results.get(news_id)
            return result.model_copy(deep=True) if result else None

    def save_bookmark(self, news_id: str) -> bool:
        with self._lock:
            if news_id not in self._news:
                raise KeyError(news_id)
            if news_id in self._bookmarks:
                return False
            self._bookmarks[news_id] = None
            return True

    def list_bookmarks(self) -> list[News]:
        with self._lock:
            return [self._news[news_id].model_copy(deep=True)
                    for news_id in self._bookmarks if news_id in self._news]


@lru_cache(maxsize=1)
def get_store() -> MemoryStore:
    return MemoryStore()
