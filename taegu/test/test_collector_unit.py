"""외부 요청 없이 GNews 수집 모듈과 테스트 진입점을 검증한다."""

import io
import logging
import traceback
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone, tzinfo
from unittest.mock import patch

import requests

from taegu.test import test_collector
from taegu.core.config import (
    CATEGORY_LABELS,
    GNEWS_TOP_HEADLINES_URL,
    REQUEST_TIMEOUT,
    NewsCategory,
)
from taegu.recommendation import collector
from taegu.recommendation.collector import NewsCollectionError

MOCK_API_KEY = "mock-key-for-collector-test"
KST = timezone(timedelta(hours=9))
START_AT = datetime(2026, 12, 3, 9, tzinfo=KST)
END_AT = datetime(2026, 12, 4, 9, tzinfo=KST)


class CollectorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(
            patch.object(collector, "GNEWS_API_KEY", MOCK_API_KEY)
        )
        self.get = self.enterContext(patch.object(collector.requests, "get"))
        self.response = self.get.return_value
        self.response.status_code = 200
        self.response.json.return_value = {"articles": []}

    def collect(self) -> list[dict]:
        return collector.collect_news("technology", START_AT, END_AT)

    def test_returns_raw_articles_and_sends_utc_params(self) -> None:
        articles = [{"id": "sample", "extra": 1}]
        self.response.json.return_value = {
            "articles": articles,
            "totalArticles": 21,
        }

        self.assertIs(self.collect(), articles)
        self.get.assert_called_once_with(
            GNEWS_TOP_HEADLINES_URL,
            params={
                "apikey": MOCK_API_KEY,
                "category": "technology",
                "lang": "ko",
                "country": "kr",
                "max": 10,
                "from": "2026-12-03T00:00:00+00:00",
                "to": "2026-12-04T00:00:00+00:00",
            },
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )

    def test_returns_empty_list(self) -> None:
        self.assertEqual(self.collect(), [])

    def test_supported_categories_and_limit_boundaries(self) -> None:
        self.assertEqual(
            {item.value: label for item, label in CATEGORY_LABELS.items()},
            {
                "nation": "국내",
                "world": "세계",
                "business": "경제",
                "technology": "기술",
                "sports": "스포츠",
                "science": "과학",
            },
        )
        for category in NewsCategory:
            for limit in (1, 25):
                with self.subTest(category=category, limit=limit):
                    collector.collect_news(category, START_AT, END_AT, limit)
                    params = self.get.call_args.kwargs["params"]
                    self.assertEqual(params["category"], category.value)
                    self.assertEqual(params["max"], limit)

    def test_rejects_unsupported_category(self) -> None:
        for category in ("health", "기술", None):
            with self.subTest(value=category), self.assertRaises(ValueError):
                collector.collect_news(category, START_AT, END_AT)
        self.get.assert_not_called()

    def test_rejects_invalid_limits(self) -> None:
        for limit in (0, -1, 26, 10.0, "10", True, False, None):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                collector.collect_news(
                    "technology", START_AT, END_AT, limit
                )
        self.get.assert_not_called()

    def test_rejects_naive_dates_and_wrong_types(self) -> None:
        for invalid in (START_AT.replace(tzinfo=None), "2026-12-03", None):
            for start, end in ((invalid, END_AT), (START_AT, invalid)):
                with (
                    self.subTest(start=start, end=end),
                    self.assertRaises(ValueError),
                ):
                    collector.collect_news("technology", start, end)
        self.get.assert_not_called()

    def test_rejects_reversed_and_equal_instants(self) -> None:
        earlier = START_AT - timedelta(seconds=1)
        same_instant = START_AT.astimezone(timezone.utc)
        for end in (earlier, same_instant):
            with self.subTest(end=end), self.assertRaises(ValueError):
                collector.collect_news("technology", START_AT, end)
        self.get.assert_not_called()

    def test_compares_actual_instants_when_wall_time_repeats(self) -> None:
        class RepeatedHour(tzinfo):
            def utcoffset(self, value: datetime) -> timedelta:
                return timedelta(hours=-4 - value.fold)

        start = datetime(2026, 11, 1, 1, 45, tzinfo=RepeatedHour())
        end = start.replace(minute=15, fold=1)

        self.assertEqual(collector.collect_news("technology", start, end), [])
        params = self.get.call_args.kwargs["params"]
        self.assertEqual(params["from"], "2026-11-01T05:45:00+00:00")
        self.assertEqual(params["to"], "2026-11-01T06:15:00+00:00")

    def test_rejects_missing_api_key_before_other_inputs(self) -> None:
        for key in (None, "", "   "):
            with (
                self.subTest(key=key),
                patch.object(collector, "GNEWS_API_KEY", key),
                self.assertRaisesRegex(NewsCollectionError, "GNEWS_API_KEY"),
            ):
                collector.collect_news("unsupported", START_AT, END_AT)
        self.get.assert_not_called()

    def test_maps_http_errors_without_reading_the_body(self) -> None:
        for status in (201, 302, 401, 429, 500):
            self.response.status_code = status
            with (
                self.subTest(status=status),
                self.assertRaisesRegex(NewsCollectionError, f"HTTP {status}"),
            ):
                self.collect()
        self.response.json.assert_not_called()

    def test_maps_request_errors_without_revealing_url(self) -> None:
        original_url = f"{GNEWS_TOP_HEADLINES_URL}?apikey={MOCK_API_KEY}"
        for exception, message in (
            (requests.exceptions.ConnectionError, "네트워크"),
            (requests.exceptions.Timeout, "시간이 초과"),
            (requests.exceptions.RequestException, "요청에 실패"),
        ):
            with self.subTest(exception=exception):
                self.get.side_effect = exception(original_url)
                with self.assertRaisesRegex(
                    NewsCollectionError, message
                ) as caught:
                    self.collect()
                self.assertIsNone(caught.exception.__context__)
                formatted = "".join(
                    traceback.format_exception(caught.exception)
                )
                self.assertNotIn(MOCK_API_KEY, formatted)

    def test_excludes_key_from_debug_logs(self) -> None:
        logger = logging.getLogger("urllib3.connectionpool")

        def request(*args: object, **kwargs: object) -> requests.Response:
            logger.debug(
                "GET %s?apikey=%s", GNEWS_TOP_HEADLINES_URL, MOCK_API_KEY
            )
            logger.debug("An unrelated connection message")
            return self.response

        self.get.side_effect = request
        original_filters = logger.filters.copy()
        with self.assertLogs(logger, level="DEBUG") as captured:
            self.collect()
        self.assertEqual(
            captured.output,
            ["DEBUG:urllib3.connectionpool:An unrelated connection message"],
        )
        self.assertEqual(logger.filters, original_filters)

    def test_maps_json_parse_error(self) -> None:
        self.response.json.side_effect = requests.exceptions.JSONDecodeError(
            "Invalid JSON", MOCK_API_KEY, 0
        )
        with self.assertRaisesRegex(
            NewsCollectionError, "JSON으로 해석"
        ) as caught:
            self.collect()
        formatted = "".join(traceback.format_exception(caught.exception))
        self.assertNotIn(MOCK_API_KEY, formatted)
        self.assertNotIn("JSONDecodeError", formatted)

    def test_rejects_non_object_json(self) -> None:
        self.response.json.return_value = []
        with self.assertRaisesRegex(NewsCollectionError, "JSON은 객체"):
            self.collect()

    def test_rejects_missing_articles(self) -> None:
        self.response.json.return_value = {"totalArticles": 0}
        with self.assertRaisesRegex(NewsCollectionError, "필드가 없습니다"):
            self.collect()

    def test_rejects_invalid_article_lists(self) -> None:
        for articles in (None, {}, "articles", [None], [{}, "invalid"]):
            self.response.json.return_value = {"articles": articles}
            with (
                self.subTest(articles=articles),
                self.assertRaisesRegex(NewsCollectionError, "객체의 리스트"),
            ):
                self.collect()


class CollectorEntryPointTests(unittest.TestCase):
    def test_reports_metadata_without_body_or_secret(self) -> None:
        body = "표시하지 않는 본문"
        articles = [
            {
                "title": "테스트 기사",
                "url": f"https://example.test/{MOCK_API_KEY}",
                "content": body,
            }
        ]
        output = io.StringIO()
        with (
            patch.object(
                test_collector, "collect_news", return_value=articles
            ) as collect,
            patch.object(test_collector, "GNEWS_API_KEY", MOCK_API_KEY),
            redirect_stdout(output),
        ):
            self.assertEqual(test_collector.main(), 0)

        collect.assert_called_once()
        category, start, end, limit = collect.call_args.args
        self.assertEqual(category, "technology")
        self.assertEqual(limit, 10)
        self.assertEqual(start.utcoffset(), timedelta(hours=9))
        self.assertEqual(end - start, timedelta(hours=24))
        self.assertIn("테스트 기사", output.getvalue())
        self.assertIn(f"본문 길이 {len(body)}자", output.getvalue())
        self.assertIn("테스트 성공", output.getvalue())
        self.assertNotIn(body, output.getvalue())
        self.assertNotIn(MOCK_API_KEY, output.getvalue())

    def test_returns_failure_exit_code(self) -> None:
        for error in (NewsCollectionError("연결 실패"), ValueError("입력 오류")):
            output = io.StringIO()
            with (
                self.subTest(error=error),
                patch.object(
                    test_collector, "collect_news", side_effect=error
                ),
                redirect_stdout(output),
            ):
                self.assertEqual(test_collector.main(), 1)
                self.assertIn("테스트 실패", output.getvalue())


if __name__ == "__main__":
    unittest.main()
