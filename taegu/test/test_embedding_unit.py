"""가상 한국어 기사와 mock HTTP 응답으로 임베딩 동작을 검증한다."""

import traceback
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import requests

from taegu.recommendation import embedding
from taegu.recommendation.embedding import NewsEmbeddingError, embed_news
from taegu.schemas.news import News


def sample_news(news_id: str, title: str, content: str) -> News:
    return News(
        news_id=news_id,
        category="technology",
        title=title,
        content=content,
        source_id="test-source",
        source="가상 기술신문",
        published_at=datetime(2026, 12, 5, tzinfo=timezone.utc),
        url=f"https://example.com/embedding-test/{news_id}",
    )


class EmbedNewsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.post = self.enterContext(patch.object(embedding.requests, "post"))
        self.response = self.post.return_value
        self.response.status_code = 200
        self.vectors = [[0.5] * 1024, [-0.25] * 1024]
        self.response.json.return_value = {"embeddings": self.vectors}
        self.articles = [
            sample_news("news-z", " 한글 기사 제목 ", " 첫 문단\n둘째 문단\n"),
            sample_news("news-a", "다른 기사 제목", "다른 기사 본문"),
        ]

    def test_posts_ordered_titles_and_bodies_once(self) -> None:
        original_order = self.articles.copy()
        before = [article.model_dump() for article in self.articles]

        result = embed_news(self.articles)

        self.assertEqual(result, self.vectors)
        self.post.assert_called_once_with(
            "http://localhost:11434/api/embed",
            json={
                "model": "bge-m3:567m",
                "input": [
                    " 한글 기사 제목 \n\n 첫 문단\n둘째 문단\n",
                    "다른 기사 제목\n\n다른 기사 본문",
                ],
                "options": {"num_ctx": 8192},
                "truncate": False,
            },
            timeout=300,
            allow_redirects=False,
        )
        self.assertEqual(self.articles, original_order)
        after = [article.model_dump() for article in self.articles]
        self.assertEqual(after, before)

    def test_empty_input_returns_empty_list_without_request(self) -> None:
        self.assertEqual(embed_news([]), [])
        self.post.assert_not_called()

    def test_rejects_bad_batch_types_and_non_news_elements(self) -> None:
        for invalid in (None, {}, "기사", (), [None], [self.articles[0], {}]):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                embed_news(invalid)
        self.post.assert_not_called()

    def test_rejects_vector_count_mismatch(self) -> None:
        for count in (0, 1, 3):
            vectors = [[1] * 1024] * count
            self.response.json.return_value = {"embeddings": vectors}
            with self.subTest(count=count):
                with self.assertRaisesRegex(NewsEmbeddingError, "벡터 수"):
                    embed_news(self.articles)

    def test_rejects_batch_if_one_vector_has_invalid_shape(self) -> None:
        for invalid in (None, (0.1,) * 1024, [], [0.1] * 1023, [0.1] * 1025):
            self.response.json.return_value = {
                "embeddings": [self.vectors[0], invalid]
            }
            with self.subTest(value_type=type(invalid)):
                with self.assertRaisesRegex(NewsEmbeddingError, "인덱스 1.*차원"):
                    embed_news(self.articles)

    def test_rejects_invalid_values_and_zero_vectors(self) -> None:
        for invalid in (
            float("nan"), float("inf"), float("-inf"), True, False,
            "0.5", None, {}, [], 10**400,
        ):
            vector = [invalid, *self.vectors[1][1:]]
            self.response.json.return_value = {
                "embeddings": [self.vectors[0], vector]
            }
            with self.subTest(value=invalid):
                with self.assertRaisesRegex(NewsEmbeddingError, "인덱스 1.*수치"):
                    embed_news(self.articles)

        self.response.json.return_value = {
            "embeddings": [self.vectors[0], [0.0, -0.0] * 512]
        }
        with self.assertRaisesRegex(NewsEmbeddingError, "모든 원소가 0"):
            embed_news(self.articles)

    def test_accepts_integer_values_in_a_nonzero_vector(self) -> None:
        vector = [-1, *([0] * 1023)]
        self.response.json.return_value = {"embeddings": [vector]}
        self.assertEqual(embed_news(self.articles[:1]), [vector])

    def test_handles_connection_timeout_and_other_request_errors(self) -> None:
        marker = "요청에 포함된 가상 기사 본문"
        for error, message in (
            (requests.exceptions.ConnectionError, "연결"),
            (requests.exceptions.Timeout, "시간"),
            (requests.exceptions.RequestException, "요청에 실패"),
        ):
            self.post.reset_mock()
            self.post.side_effect = error(marker)
            with self.subTest(error=error):
                expect = self.assertRaisesRegex(NewsEmbeddingError, message)
                with expect as caught:
                    embed_news(self.articles)
                formatted = traceback.format_exception(caught.exception)
                self.assertNotIn(marker, "".join(formatted))
                self.post.assert_called_once()

    def test_handles_http_errors_without_echoing_the_body(self) -> None:
        marker = "응답에 포함된 가상 기사 본문"
        self.response.json.return_value = {"error": marker}
        for status in (302, 400, 404, 500):
            self.post.reset_mock()
            self.response.status_code = status
            with self.subTest(status=status):
                expect = self.assertRaisesRegex(
                    NewsEmbeddingError, f"HTTP {status}"
                )
                with expect as caught:
                    embed_news(self.articles)
                self.assertNotIn(marker, str(caught.exception))
                self.post.assert_called_once()

    def test_reports_context_limit_without_echoing_article_text(self) -> None:
        self.response.status_code = 400
        marker = "요청에 포함된 가상 기사 본문"
        self.response.json.return_value = {
            "error": f"input length exceeds maximum context length: {marker}"
        }
        with self.assertRaisesRegex(
            NewsEmbeddingError, "컨텍스트 길이 8192"
        ) as caught:
            embed_news(self.articles)
        self.assertNotIn(marker, str(caught.exception))
        self.post.assert_called_once()

    def test_rejects_invalid_json_or_embeddings(self) -> None:
        marker = "디코딩 오류에 포함된 가상 기사 본문"
        self.response.json.side_effect = requests.exceptions.JSONDecodeError(
            marker, marker, 0
        )
        with self.assertRaisesRegex(NewsEmbeddingError, "JSON") as caught:
            embed_news(self.articles)
        formatted = traceback.format_exception(caught.exception)
        self.assertNotIn(marker, "".join(formatted))

        self.response.json.side_effect = None
        bodies = ([], None, {}, {"embeddings": None}, {"embeddings": "text"})
        for body in bodies:
            self.response.json.return_value = body
            with self.subTest(body=body):
                with self.assertRaisesRegex(NewsEmbeddingError, "embeddings"):
                    embed_news(self.articles)


if __name__ == "__main__":
    unittest.main()
