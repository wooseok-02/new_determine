import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

from services.store import MemoryStore


class FeedTests(unittest.TestCase):
    def test_team_collector_articles_reach_news_store(self):
        from services.news_feed import collect_recent_news
        store = MemoryStore()
        now = datetime(2026, 12, 5, tzinfo=timezone.utc)
        article = {
            "id": "gnews-1", "title": "기사 제목", "content": "기사 본문",
            "source": {"id": "source-1", "name": "언론사"},
            "publishedAt": "2026-12-04T12:00:00Z",
            "url": "https://example.com/article",
        }
        with patch("taegu.recommendation.collector.collect_news", return_value=[article]) as collect:
            count = collect_recent_news("technology", store, now=now)
        self.assertEqual(count, 1)
        self.assertEqual(store.get_news("gnews-1").title, "기사 제목")
        collect.assert_called_once_with(
            "technology", now - timedelta(days=1), now, limit=10,
        )


if __name__ == "__main__":
    unittest.main()
