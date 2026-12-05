"""가상 기사로 코사인 유사도와 Complete Linkage 군집화를 검증한다."""

import unittest
from math import inf, nan, nextafter
from unittest.mock import patch

from taegu.core.config import NewsCategory
from taegu.recommendation.clustering import cluster_news, cosine_similarity
from taegu.test.test_filter import sample_news


class CosineSimilarityTests(unittest.TestCase):
    def test_calculates_parallel_orthogonal_and_opposite_vectors(self) -> None:
        self.assertEqual(cosine_similarity([2, 2], [3, 3]), 1.0)
        self.assertEqual(cosine_similarity([1, 0], [0, 5]), 0.0)
        self.assertEqual(cosine_similarity([1, 1], [-3, -3]), -1.0)
        self.assertEqual(cosine_similarity([1, 0], [4, 3]), 0.8)

    def test_handles_very_large_and_very_small_finite_values(self) -> None:
        large = [1e308, 1e308]
        small = [1e-300, 1e-300]
        self.assertEqual(cosine_similarity(large, small), 1.0)

    def test_rejects_invalid_vectors(self) -> None:
        for a, b in (
            ([1], [1, 0]), ([], []), ([1], []), ([0, 0], [1, 0]),
            ([1], [0]), ([inf], [1]), ([1], [nan]), ([True], [1]),
            (["1"], [1]), ([10**400], [1]), ((1,), [1]),
        ):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                cosine_similarity(a, b)


class ClusterNewsTests(unittest.TestCase):
    def test_groups_same_event_but_separates_related_topic(self) -> None:
        launch = sample_news("launch", title="가상기업, 새 AI 반도체 공개")
        report = sample_news("report", title="가상기업의 차세대 AI 칩 발표")
        factory = sample_news("factory", title="가상기업, 반도체 공장 증설")
        articles = [launch, report, factory]
        embeddings = [[1, 0], [4, 3], [0, 1]]

        self.assertEqual(
            cluster_news(articles, embeddings), [[launch, report], [factory]]
        )

    def test_complete_linkage_prevents_chain_merge(self) -> None:
        articles = [sample_news(label) for label in "ABC"]
        a, b, c = embeddings = [[1, 0], [4, 3], [1, 4]]
        self.assertGreaterEqual(cosine_similarity(a, b), 0.75)
        self.assertGreaterEqual(cosine_similarity(b, c), 0.75)
        self.assertLess(cosine_similarity(a, c), 0.75)

        self.assertEqual(
            cluster_news(articles, embeddings), [articles[:2], articles[2:]]
        )

    def test_merges_at_threshold_and_separates_below_it(self) -> None:
        articles = [sample_news("a"), sample_news("b")]
        embeddings = [[1, 0], [4, 3]]
        self.assertEqual(cluster_news(articles, embeddings, 0.8), [articles])
        self.assertEqual(
            cluster_news(articles, embeddings, nextafter(0.8, 1.0)),
            [[articles[0]], [articles[1]]],
        )
        boundaries = (([[1, 0], [0, 1]], 0), ([[2, 2], [3, 3]], 1))
        for vectors, threshold in boundaries:
            with self.subTest(threshold=threshold):
                self.assertEqual(
                    cluster_news(articles, vectors, threshold), [articles]
                )

    def test_resolves_ties_by_input_order(self) -> None:
        articles = [sample_news(label) for label in "ABC"]
        embeddings = [[1, 0], [1, 1], [0, 1]]
        self.assertEqual(
            cluster_news(articles, embeddings, threshold=0.7),
            [articles[:2], articles[2:]],
        )

    def test_preserves_input_order_and_objects_after_merges(self) -> None:
        articles = [sample_news(label) for label in "ABCD"]
        embeddings = [[1, 0], [1, 1], [1, 0], [1, 1]]
        originals = articles.copy()
        fields = [article.model_dump() for article in articles]
        vector_values = [vector.copy() for vector in embeddings]

        result = cluster_news(articles, embeddings, 0.7)

        self.assertEqual(result, [originals])
        self.assertIsNot(result[0], articles)
        for grouped, original in zip(result[0], originals):
            self.assertIs(grouped, original)
        self.assertEqual(articles, originals)
        actual_fields = [article.model_dump() for article in articles]
        self.assertEqual(actual_fields, fields)
        self.assertEqual(embeddings, vector_values)

    def test_keeps_empty_and_singleton_results(self) -> None:
        article = sample_news("single")
        self.assertEqual(cluster_news([], []), [])
        self.assertEqual(cluster_news([article], [[1, 0]]), [[article]])
        with self.assertRaises(ValueError):
            cluster_news([article], [[0]])

    def test_rejects_article_and_embedding_count_mismatch(self) -> None:
        article = sample_news("a")
        for articles, embeddings in (([], [[1]]), ([article], [])):
            with self.subTest(articles=articles):
                with self.assertRaisesRegex(ValueError, "벡터 수"):
                    cluster_news(articles, embeddings)
        with self.assertRaisesRegex(ValueError, "벡터 길이"):
            cluster_news([article, sample_news("b")], [[1], [1, 0]])

    def test_rejects_invalid_threshold_even_for_empty_input(self) -> None:
        for threshold in (-0.01, 1.01, nan, inf, -inf, True, "0.75", None):
            with (
                self.subTest(threshold=threshold),
                self.assertRaisesRegex(ValueError, "임계값"),
            ):
                cluster_news([], [], threshold)

    def test_rejects_multiple_article_categories(self) -> None:
        articles = [
            sample_news("a"),
            sample_news("b", category=NewsCategory.BUSINESS),
        ]
        with self.assertRaisesRegex(ValueError, "카테고리"):
            cluster_news(articles, [[1], [1]])

    def test_groups_the_existing_a05_similarity_matrix(self) -> None:
        matrix = [
            [1.0000, 0.8347, 0.5796, 0.3573],
            [0.8347, 1.0000, 0.5992, 0.3824],
            [0.5796, 0.5992, 1.0000, 0.4093],
            [0.3573, 0.3824, 0.4093, 1.0000],
        ]
        articles = [sample_news(label) for label in "ABCD"]
        embeddings = [[float(index + 1)] for index in range(len(articles))]

        def measured_similarity(a: list[float], b: list[float]) -> float:
            return matrix[int(a[0]) - 1][int(b[0]) - 1]

        with patch(
            "taegu.recommendation.clustering.cosine_similarity",
            side_effect=measured_similarity,
        ) as cosine:
            self.assertEqual(
                cluster_news(articles, embeddings),
                [articles[:2], [articles[2]], [articles[3]]],
            )
        self.assertEqual(cosine.call_count, 6)


if __name__ == "__main__":
    unittest.main()
