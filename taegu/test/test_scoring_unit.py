"""가상 사건으로 중요도 지표의 정규화와 시간 범위를 검증한다."""

import unittest
from datetime import datetime, timedelta, timezone

from taegu.recommendation.scoring import score_clusters
from taegu.schemas.news import News
from taegu.test.test_filter import sample_news

START_AT = datetime(2026, 12, 5, tzinfo=timezone.utc)
END_AT = START_AT + timedelta(days=1)


def article(news_id: str, hour: int, source_id: str = "a") -> News:
    news = sample_news(news_id, published_at=START_AT + timedelta(hours=hour))
    fields = news.model_dump()
    fields["source_id"] = source_id
    return News(**fields)


class ScoreClustersTests(unittest.TestCase):
    def test_normalizes_volume_using_largest_cluster(self) -> None:
        first = [article("a", 12)]
        largest = [article("b", 12), article("c", 12)]
        small, big = score_clusters([first, largest], START_AT, END_AT)
        self.assertAlmostEqual(small, 0.7)
        self.assertAlmostEqual(big, 0.9)

    def test_counts_distinct_source_ids_and_normalizes_diversity(self) -> None:
        single_source = [article("a", 12, "one"), article("b", 12, "one")]
        two_sources = [article("c", 12, "one"), article("d", 12, "two")]
        scores = score_clusters([two_sources, single_source], START_AT, END_AT)
        self.assertAlmostEqual(scores[0], 0.9)
        self.assertAlmostEqual(scores[1], 0.7)

    def test_uses_latest_article_and_equivalent_time_bounds(self) -> None:
        cluster = [article("a", 18), article("b", 6)]
        kst = timezone(timedelta(hours=9))
        score_utc = score_clusters([cluster], START_AT, END_AT)
        score_kst = score_clusters([cluster], START_AT.astimezone(kst), END_AT)
        self.assertEqual(score_utc, score_kst)
        self.assertAlmostEqual(score_utc[0], 0.95)

    def test_clamps_recency_outside_the_requested_period(self) -> None:
        groups = [[article("a", hour)] for hour in (-1, 0, 12, 24, 25)]
        scores = score_clusters(groups, START_AT, END_AT)
        for actual, expected in zip(scores, (0.8, 0.8, 0.9, 1.0, 1.0)):
            self.assertAlmostEqual(actual, expected)
            self.assertLessEqual(actual, 1.0)

    def test_combines_three_metrics_and_preserves_cluster_order(self) -> None:
        volume = [article(f"v{i}", 6) for i in range(4)]
        diversity = [article(f"d{i}", 18, str(i)) for i in range(2)]
        groups = [diversity, volume]
        before = [cluster.copy() for cluster in groups]
        scores = score_clusters(groups, START_AT, END_AT)
        self.assertAlmostEqual(scores[0], 0.75)
        self.assertAlmostEqual(scores[1], 0.65)
        self.assertEqual(groups, before)

    def test_handles_empty_list_and_rejects_empty_cluster(self) -> None:
        self.assertEqual(score_clusters([], START_AT, END_AT), [])
        with self.assertRaises(ValueError):
            score_clusters([[article("a", 1)], []], START_AT, END_AT)

    def test_validates_bounds_even_without_clusters(self) -> None:
        for start, end in (
            (START_AT.replace(tzinfo=None), END_AT),
            (START_AT, END_AT.replace(tzinfo=None)),
            (START_AT, START_AT),
            (END_AT, START_AT),
            ("2026-12-05", END_AT),
        ):
            with (
                self.subTest(start=start, end=end),
                self.assertRaises(ValueError),
            ):
                score_clusters([], start, end)


if __name__ == "__main__":
    unittest.main()
