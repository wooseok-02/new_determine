"""가상 News 객체로 규칙 기반 필터와 요청 조건 검증을 테스트한다."""

import unittest
from datetime import timedelta, timezone

from taegu.core.config import NewsCategory
from taegu.recommendation.filter import filter_news
from taegu.test.test_filter import END_AT, START_AT, sample_news

CATEGORY = NewsCategory.TECHNOLOGY
LOGGER = "taegu.recommendation.filter"


class FilterNewsTests(unittest.TestCase):
    def test_matches_each_category_by_string_and_enum(self) -> None:
        articles = [sample_news("same-id", category=c) for c in NewsCategory]
        for article in articles:
            for category in (article.category, article.category.value):
                with self.subTest(category=category, form=type(category)):
                    filtered = filter_news(
                        articles, category, START_AT, END_AT
                    )
                    self.assertEqual(filtered, [article])

    def test_rejects_unsupported_category_even_with_no_articles(self) -> None:
        for category in ("health", "기술", None, b"technology", [CATEGORY]):
            with self.subTest(value=category), self.assertRaises(ValueError):
                filter_news([], category, START_AT, END_AT)

    def test_applies_half_open_publication_window(self) -> None:
        before_start = sample_news(
            "before-start", published_at=START_AT - timedelta(microseconds=1)
        )
        at_start = sample_news("at-start", published_at=START_AT)
        inside = sample_news(
            "inside", published_at=END_AT - timedelta(microseconds=1)
        )
        at_end = sample_news("at-end", published_at=END_AT)
        after_end = sample_news(
            "after-end", published_at=END_AT + timedelta(microseconds=1)
        )
        articles = [before_start, at_start, inside, at_end, after_end]

        self.assertEqual(
            filter_news(articles, CATEGORY, START_AT, END_AT),
            [at_start, inside],
        )

    def test_kst_utc_and_mixed_timezones_define_the_same_window(self) -> None:
        kst = timezone(timedelta(hours=9))
        start_kst = START_AT.astimezone(kst)
        end_kst = END_AT.astimezone(kst)
        within = sample_news("within", published_at=start_kst)
        articles = [within, sample_news("at-end", published_at=end_kst)]

        for start_at, end_at in (
            (START_AT, END_AT), (start_kst, end_kst), (start_kst, END_AT),
        ):
            with self.subTest(start_at=start_at, end_at=end_at):
                self.assertEqual(
                    filter_news(articles, CATEGORY, start_at, end_at), [within]
                )

    def test_rejects_naive_or_non_datetime_bounds(self) -> None:
        for invalid in (START_AT.replace(tzinfo=None), "2026-12-05", None):
            for start_at, end_at in ((invalid, END_AT), (START_AT, invalid)):
                with (
                    self.subTest(start_at=start_at, end_at=end_at),
                    self.assertRaises(ValueError),
                ):
                    filter_news([], CATEGORY, start_at, end_at)

    def test_rejects_empty_or_reversed_publication_window(self) -> None:
        kst = timezone(timedelta(hours=9))
        earlier = START_AT - timedelta(hours=1)
        invalid_ends = (START_AT.astimezone(kst), earlier)
        for end_at in invalid_ends:
            with self.subTest(end_at=end_at), self.assertRaises(ValueError):
                filter_news([], CATEGORY, START_AT, end_at)

    def test_rejects_non_list_batches(self) -> None:
        for articles in ((), {}, None, "news", sample_news("one"), iter([])):
            with (
                self.subTest(articles=articles),
                self.assertRaisesRegex(ValueError, "articles"),
            ):
                filter_news(articles, CATEGORY, START_AT, END_AT)

    def test_preserves_order_and_first_accepted_objects(self) -> None:
        first = sample_news("n3", published_at=START_AT + timedelta(minutes=5))
        duplicate_id = sample_news("n3", url="https://example.com/different")
        duplicate_url = sample_news("n4", url=first.url)
        same_event = sample_news(
            "n1", title="삼성 차세대 AI 반도체 발표", source="가상통신사"
        )
        articles = [first, duplicate_id, duplicate_url, same_event]
        original = articles.copy()
        original_fields = [article.model_dump() for article in articles]

        filtered = filter_news(articles, CATEGORY, START_AT, END_AT)

        self.assertEqual(filtered, [first, same_event])
        self.assertIs(filtered[0], first)
        self.assertIs(filtered[1], same_event)
        self.assertIsNot(filtered, articles)
        self.assertEqual(articles, original)
        self.assertEqual(
            [article.model_dump() for article in articles], original_fields
        )

    def test_matches_duplicate_urls_by_exact_string(self) -> None:
        articles = [
            sample_news("n1", url="https://example.com/news?p=1&q=2"),
            sample_news("n2", url="https://example.com/news?q=2&p=1"),
            sample_news("n3", url="https://EXAMPLE.com/news?p=1&q=2"),
            sample_news("n4", url="https://example.com/news"),
        ]
        self.assertEqual(
            filter_news(articles, CATEGORY, START_AT, END_AT), articles
        )

    def test_rejected_category_and_date_do_not_reserve_id_or_url(self) -> None:
        wrong_category = sample_news("a", category=NewsCategory.BUSINESS)
        wrong_date = sample_news("b", published_at=END_AT)
        valid_a = sample_news("a")
        valid_b = sample_news("b")
        articles = [wrong_category, wrong_date, valid_a, valid_b]
        self.assertEqual(
            filter_news(articles, CATEGORY, START_AT, END_AT),
            [valid_a, valid_b],
        )

    def test_rejected_duplicate_does_not_reserve_other_key(self) -> None:
        first = sample_news("a")
        duplicate_id = sample_news("a", url="https://example.com/unused")
        duplicate_url = sample_news("b", url=first.url)
        valid_id = sample_news("b")
        valid_url = sample_news("c", url=duplicate_id.url)
        articles = [first, duplicate_id, duplicate_url, valid_id, valid_url]
        self.assertEqual(
            filter_news(articles, CATEGORY, START_AT, END_AT),
            [first, valid_id, valid_url],
        )

    def test_handles_empty_and_entirely_rejected_lists(self) -> None:
        outside = sample_news("outside", published_at=END_AT)
        self.assertEqual(filter_news([], CATEGORY, START_AT, END_AT), [])
        self.assertEqual(
            filter_news([outside], CATEGORY, START_AT, END_AT), []
        )

    def test_category_calls_keep_independent_state(self) -> None:
        technology = sample_news("shared")
        business = sample_news("shared", category=NewsCategory.BUSINESS)
        articles = [technology, business]
        for article in (technology, business, technology):
            with self.subTest(category=article.category):
                self.assertEqual(
                    filter_news(articles, article.category, START_AT, END_AT),
                    [article],
                )

    def test_logs_only_indices_and_the_four_expected_reasons(self) -> None:
        marker = "synthetic-private-article-data"
        first = sample_news(marker)
        wrong_category = sample_news(marker, category=NewsCategory.WORLD)
        wrong_date = sample_news(marker, published_at=END_AT)
        duplicate_url = sample_news("b", url=first.url)
        articles = [first, wrong_category, wrong_date, first, duplicate_url]

        with self.assertLogs(LOGGER, "INFO") as captured:
            filter_news(articles, CATEGORY, START_AT, END_AT)

        self.assertEqual(
            [record.getMessage() for record in captured.records],
            [
                "기사 인덱스 1 제외 (카테고리 불일치)",
                "기사 인덱스 2 제외 (발행 기간 이탈)",
                "기사 인덱스 3 제외 (기사 ID 중복)",
                "기사 인덱스 4 제외 (원문 URL 중복)",
            ],
        )


if __name__ == "__main__":
    unittest.main()
