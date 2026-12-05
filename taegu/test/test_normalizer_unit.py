"""가상 기사로 News 모델과 GNews 정규화 함수를 검증한다."""

import json
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from pydantic import ValidationError

from taegu.core.config import NewsCategory
from taegu.recommendation.normalizer import (
    NewsNormalizationError,
    normalize_article,
    normalize_articles,
)
from taegu.schemas.news import News

PUBLISHED_UTC = datetime(2026, 12, 4, 3, 4, 1, tzinfo=timezone.utc)
CATEGORY = NewsCategory.TECHNOLOGY
LOGGER = "taegu.recommendation.normalizer"
TEXT_FIELDS = {"news_id", "title", "content", "source_id", "source", "url"}


def sample_article(news_id: str = "article_001") -> dict:
    return {
        "id": news_id,
        "title": "AI 기술 연구 결과 발표",
        "content": "  첫 문단입니다.\r\n\r\n두 번째 문단입니다.\n",
        "source": {"id": "source_001", "name": "테스트언론사"},
        "publishedAt": "2026-12-04T03:04:01Z",
        "url": "https://example.com/news/1?b=2&a=1",
        "description": "테스트용 요약",
        "category": "sports",
    }


class NewsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.news = normalize_article(sample_article(), CATEGORY)
        self.fields = self.news.model_dump()

    def test_has_exactly_eight_required_fields(self) -> None:
        self.assertEqual(
            set(News.model_fields), TEXT_FIELDS | {"category", "published_at"}
        )
        for field in News.model_fields:
            with self.subTest(field=field):
                fields = self.fields.copy()
                del fields[field]
                with self.assertRaises(ValidationError):
                    News(**fields)
                with self.assertRaises(ValidationError):
                    News(**dict(self.fields, **{field: None}))

    def test_rejects_invalid_direct_text_inputs(self) -> None:
        for field in TEXT_FIELDS:
            for invalid in ("", " \t\n", 123, 1.25, True, [], {}, b"text"):
                with self.subTest(field=field, invalid=invalid):
                    with self.assertRaises(ValidationError):
                        News(**dict(self.fields, **{field: invalid}))

    def test_validates_category_and_utc_on_direct_creation(self) -> None:
        with self.assertRaises(ValidationError):
            News(**dict(self.fields, category="health"))
        naive = PUBLISHED_UTC.replace(tzinfo=None)
        with self.assertRaises(ValidationError):
            News(**dict(self.fields, published_at=naive))
        kst = timezone(timedelta(hours=9))
        fields = dict(
            self.fields,
            category="technology",
            published_at=PUBLISHED_UTC.astimezone(kst),
        )
        news = News(**fields)
        self.assertIs(news.category, CATEGORY)
        self.assertIs(news.published_at.tzinfo, timezone.utc)
        self.assertEqual(news.published_at, PUBLISHED_UTC)

    def test_rejects_malformed_direct_urls(self) -> None:
        for url in (
            "example.com/news", "//example.com/news", "ftp://example.com",
            "https://", "https:///example.com", "https://bad host.test",
            "https://example.com:bad", "https://bad..example.com",
            "https://-bad.example.com", "https://256.0.0.1", "https://[::q]",
            "https://example.com/\nnews", "https://example.com\\news",
        ):
            with self.subTest(url=url), self.assertRaises(ValidationError):
                News(**dict(self.fields, url=url))

    def test_preserves_valid_urls_as_strings(self) -> None:
        for url in (
            "http://EXAMPLE.com:8080/path?q=two%20words#fragment",
            "HTTPS://example.com",
            "https://[2001:db8::1]/news",
            "https://127.0.0.1/news",
            "https://例え.テスト/記事",
        ):
            with self.subTest(url=url):
                news = News(**dict(self.fields, url=url))
                self.assertIsInstance(news.url, str)
                self.assertEqual(news.url, url)

    def test_json_serialization_and_round_trip(self) -> None:
        self.assertIs(self.fields["category"], CATEGORY)
        self.assertEqual(self.fields["published_at"], PUBLISHED_UTC)
        json_fields = self.news.model_dump(mode="json")
        serialized = self.news.model_dump_json()

        self.assertEqual(set(json_fields), set(News.model_fields))
        self.assertEqual(len(json_fields), 8)
        self.assertEqual(json_fields["category"], "technology")
        self.assertIn(json_fields["published_at"], (
            "2026-12-04T03:04:01Z", "2026-12-04T03:04:01+00:00",
        ))
        self.assertEqual(json.loads(serialized), json_fields)
        self.assertEqual(News.model_validate_json(serialized), self.news)
        self.assertEqual(News.model_validate(json_fields), self.news)


class NormalizeArticleTests(unittest.TestCase):
    def test_maps_all_fields_without_mutating_article_or_body(self) -> None:
        article = sample_article()
        original = deepcopy(article)
        news = normalize_article(article, CATEGORY.value)

        self.assertEqual(news.model_dump(), {
            "news_id": "article_001",
            "category": CATEGORY,
            "title": "AI 기술 연구 결과 발표",
            "content": original["content"],
            "source_id": "source_001",
            "source": "테스트언론사",
            "published_at": PUBLISHED_UTC,
            "url": "https://example.com/news/1?b=2&a=1",
        })
        self.assertEqual(article, original)

    def test_reuses_all_six_categories_by_string_and_enum(self) -> None:
        self.assertEqual(len(NewsCategory), 6)
        for category in NewsCategory:
            for value in (category, category.value):
                with self.subTest(category=category, input_type=type(value)):
                    news = normalize_article(sample_article(), value)
                    self.assertIs(news.category, category)

    def test_parses_timezones_to_utc(self) -> None:
        kst = timezone(timedelta(hours=9))
        for date in (
            "2026-12-04T03:04:01Z", "2026-12-04T03:04:01+00:00",
            "2026-12-04T12:04:01+09:00", "2026-12-03T22:04:01-05:00",
            PUBLISHED_UTC.astimezone(kst),
        ):
            with self.subTest(date=date):
                news = normalize_article(
                    dict(sample_article(), publishedAt=date), CATEGORY
                )
                self.assertEqual(news.published_at, PUBLISHED_UTC)
                self.assertIs(news.published_at.tzinfo, timezone.utc)

    def test_rejects_invalid_article_type_or_category(self) -> None:
        for article in (None, [], "text", 123):
            with (
                self.subTest(article=article),
                self.assertRaisesRegex(NewsNormalizationError, "article"),
            ):
                normalize_article(article, CATEGORY)
        for category in ("health", None, b"technology", 1):
            with self.subTest(value=category), self.assertRaises(ValueError):
                normalize_article(sample_article(), category)

    def test_rejects_missing_article_and_source_fields(self) -> None:
        required = ("id", "title", "content", "source", "publishedAt", "url")
        for field in required:
            article = sample_article()
            del article[field]
            with self.subTest(field=field):
                with self.assertRaisesRegex(NewsNormalizationError, field):
                    normalize_article(article, CATEGORY)

        for field in ("id", "name"):
            article = sample_article()
            del article["source"][field]
            with self.subTest(field=field):
                with self.assertRaisesRegex(
                    NewsNormalizationError, rf"source\.{field}"
                ):
                    normalize_article(article, CATEGORY)

    def test_rejects_invalid_source_and_maps_model_errors(self) -> None:
        for source in (None, [], "publisher", 1):
            article = dict(sample_article(), source=source)
            with (
                self.subTest(source=source),
                self.assertRaisesRegex(NewsNormalizationError, "source"),
            ):
                normalize_article(article, CATEGORY)

        for field, invalid, model_field in (
            ("id", 123, "news_id"), ("title", None, "title"),
            ("content", " \n ", "content"), ("url", "url", "url"),
            ("source", {"id": [], "name": "publisher"}, "source_id"),
            ("source", {"id": "publisher", "name": {}}, "source"),
        ):
            article = dict(sample_article(), **{field: invalid})
            with (
                self.subTest(field=field, invalid=invalid),
                self.assertRaisesRegex(NewsNormalizationError, model_field),
            ):
                normalize_article(article, CATEGORY)

    def test_rejects_invalid_or_naive_publication_dates(self) -> None:
        for date in (
            "invalid", "2026-02-31T12:00:00Z", "2026-12-04T03:04:01",
            "2026-12-04", PUBLISHED_UTC.replace(tzinfo=None),
            None, 1764800000, "1764800000", True, {},
        ):
            with self.subTest(date=date):
                with self.assertRaisesRegex(
                    NewsNormalizationError, "published_at"
                ):
                    normalize_article(
                        dict(sample_article(), publishedAt=date), CATEGORY
                    )


class NormalizeArticlesTests(unittest.TestCase):
    def test_returns_all_successes_in_input_order(self) -> None:
        articles = [sample_article("last"), sample_article("first")]
        news = normalize_articles(articles, CATEGORY.value)
        self.assertEqual([item.news_id for item in news], ["last", "first"])

    def test_skips_invalid_elements_and_logs_only_safe_details(self) -> None:
        marker = "synthetic-secret-in-raw-data"
        invalid = dict(sample_article(), content=marker, url=marker)
        articles = [sample_article("a"), invalid, None, sample_article("b")]

        with self.assertLogs(LOGGER, "WARNING") as captured:
            news = normalize_articles(articles, CATEGORY)
        self.assertEqual([item.news_id for item in news], ["a", "b"])
        self.assertEqual(len(captured.records), 2)
        self.assertRegex(captured.output[0], r"인덱스 1.*url")
        self.assertRegex(captured.output[1], r"인덱스 2.*article")
        self.assertNotIn(marker, "\n".join(captured.output))

        with self.assertRaises(NewsNormalizationError) as caught:
            normalize_article(invalid, CATEGORY)
        self.assertNotIn(marker, str(caught.exception))
        self.assertIsNone(caught.exception.__context__)

    def test_handles_empty_or_entirely_invalid_batch(self) -> None:
        with self.assertNoLogs(LOGGER, "WARNING"):
            self.assertEqual(normalize_articles([], CATEGORY), [])
        with self.assertLogs(LOGGER, "WARNING") as captured:
            self.assertEqual(normalize_articles([{}, {}], CATEGORY), [])
        self.assertEqual(len(captured.records), 2)

    def test_rejects_invalid_batch_input_before_processing(self) -> None:
        with patch(f"{LOGGER}.normalize_article") as normalize:
            for articles in ({}, None, "text", (), iter([])):
                with self.subTest(articles=articles):
                    with self.assertRaisesRegex(ValueError, "articles"):
                        normalize_articles(articles, CATEGORY)
            for articles in ([], [sample_article()]):
                with self.assertRaisesRegex(ValueError, "category"):
                    normalize_articles(articles, "health")
            normalize.assert_not_called()

    def test_propagates_unexpected_programming_errors(self) -> None:
        with patch(f"{LOGGER}.normalize_article", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                normalize_articles([sample_article()], CATEGORY)

    def test_retains_articles_for_a04_filters(self) -> None:
        article = dict(
            sample_article(), title="KBS 뉴스", content="본문 [15 chars]"
        )
        news = normalize_articles([article, article], CATEGORY)
        self.assertEqual(len(news), 2)
        self.assertEqual(news[0], news[1])
        self.assertEqual(news[0].title, "KBS 뉴스")
        self.assertEqual(news[0].content, "본문 [15 chars]")


if __name__ == "__main__":
    unittest.main()
