"""가상 기사로 추천 단위 테스트와 실제 로컬 임베딩 실행을 구분한다."""

import sys
import unittest
from datetime import datetime, timedelta, timezone
from time import perf_counter
from types import FrameType
from unittest.mock import call, patch

from taegu.core.config import SIMILARITY_THRESHOLD, NewsCategory
from taegu.recommendation import pipeline
from taegu.recommendation.collector import NewsCollectionError
from taegu.recommendation.embedding import NewsEmbeddingError
from taegu.schemas.news import News

START_AT = datetime(2026, 12, 5, tzinfo=timezone.utc)
END_AT = START_AT + timedelta(days=1)


def raw_article(
    news_id: str,
    hour: int,
    source_id: str = "가상신문",
    title: str = "가상 기술 연구 발표",
    content: str = "가상 연구팀이 기술 시험 결과를 발표했다.",
) -> dict:
    return {
        "id": news_id,
        "title": title,
        "content": content,
        "source": {"id": source_id, "name": source_id},
        "publishedAt": (START_AT + timedelta(hours=hour)).isoformat(),
        "url": f"https://example.com/recommendation/{news_id}",
    }


class RecommendNewsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.collect = self.enterContext(
            patch.object(pipeline, "collect_news")
        )
        self.embed = self.enterContext(patch.object(pipeline, "embed_news"))

    def recommend(self, **options: int) -> list[News]:
        return pipeline.recommend_news(
            "technology", START_AT, END_AT, **options
        )

    def test_ranks_by_importance_and_limits_to_three_events(self) -> None:
        self.collect.return_value = [
            raw_article("older", 3),
            raw_article("newer", 20),
            raw_article("middle", 8),
            raw_article("group-first", 1, "가상신문 A"),
            raw_article("group-second", 2, "가상신문 B"),
        ]
        self.embed.return_value = [
            [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0],
            [0, 0, 0, 1], [0, 0, 0, 1],
        ]

        result = self.recommend(limit=12, top_k=9)

        ids = [news.news_id for news in result]
        self.assertEqual(ids, ["group-second", "newer", "middle"])
        self.assertIsInstance(result, list)
        self.collect.assert_called_once_with(
            "technology", START_AT, END_AT, 12
        )
        self.embed.assert_called_once()
        batch = self.embed.call_args.args[0]
        embedded = {news.news_id: news for news in batch}
        for news in result:
            self.assertIsInstance(news, News)
            self.assertIs(news, embedded[news.news_id])

    def test_uses_recency_and_stable_order_for_equal_importance(self) -> None:
        self.collect.return_value = [
            raw_article("older", 3),
            raw_article("recent-first", 20),
            raw_article("recent-second", 20),
        ]
        self.embed.return_value = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]

        with patch.object(pipeline, "score_clusters", return_value=[0.5] * 3):
            result = self.recommend(top_k=2)

        ids = [news.news_id for news in result]
        self.assertEqual(ids, ["recent-first", "recent-second"])

    def test_picks_highest_mean_similarity_before_recency(self) -> None:
        self.collect.return_value = [
            raw_article("latest", 20),
            raw_article("central", 2),
            raw_article("other", 18),
        ]
        self.embed.return_value = [[3, 1], [1, 0], [3, -1]]

        result = self.recommend()

        self.assertEqual([news.news_id for news in result], ["central"])
        self.embed.assert_called_once()

    def test_representative_ties_use_recency_then_order(self) -> None:
        self.collect.return_value = [
            raw_article("older", 1),
            raw_article("recent-first", 10),
            raw_article("recent-second", 10),
        ]
        self.embed.return_value = [[1, 0]] * 3

        result = self.recommend()

        self.assertEqual([news.news_id for news in result], ["recent-first"])

    def test_skips_embedding_when_filter_drops_all_articles(self) -> None:
        self.collect.return_value = [raw_article("outside", 24)]
        self.assertEqual(self.recommend(), [])
        self.embed.assert_not_called()

    def test_propagates_collection_and_embedding_errors(self) -> None:
        self.collect.side_effect = NewsCollectionError("수집 오류")
        with self.assertRaises(NewsCollectionError):
            self.recommend()
        self.embed.assert_not_called()

        self.collect.side_effect = None
        self.collect.return_value = [raw_article("a", 6)]
        self.embed.side_effect = NewsEmbeddingError("임베딩 오류")
        with self.assertRaises(NewsEmbeddingError):
            self.recommend()
        self.embed.assert_called_once()

    def test_rejects_invalid_top_k_before_collection(self) -> None:
        for invalid in (0, -1, 1.5, True, "3"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                self.recommend(top_k=invalid)
        self.collect.assert_not_called()

    def test_combines_distinct_categories_in_selection_order(self) -> None:
        self.collect.return_value = [raw_article("shared", 12)]
        self.embed.return_value = [[1, 0]]

        result = pipeline.recommend_categories(
            ["sports", NewsCategory.TECHNOLOGY, NewsCategory.SPORTS],
            START_AT,
            END_AT,
        )

        self.assertEqual(
            [news.category for news in result],
            [NewsCategory.SPORTS, NewsCategory.TECHNOLOGY],
        )
        ids = [news.news_id for news in result]
        self.assertEqual(ids, ["shared", "shared"])
        self.assertEqual(self.collect.call_args_list, [
            call("sports", START_AT, END_AT, 10),
            call("technology", START_AT, END_AT, 10),
        ])
        self.assertEqual(self.embed.call_count, 2)


def main() -> None:
    """GNews만 대체하고 기존 Ollama로 추천 전 과정을 실행한다."""
    raw_articles = [
        raw_article(
            "chip-a", 4, "가상기술신문", "별빛연구소, 저전력 AI 반도체 공개",
            "별빛연구소가 저전력 AI 반도체 별빛칩을 공개했다. "
            "영상 인식 테스트에서 전력 사용량을 기존 제품보다 줄였다.",
        ),
        raw_article(
            "chip-b", 7, "가상전자일보", "별빛연구소, AI 반도체 별빛칩 공개",
            "별빛연구소가 전력 효율을 개선한 AI 반도체 별빛칩을 공개했다. "
            "시험에서는 영상 인식에 드는 전력 사용량이 줄었다.",
        ),
        raw_article(
            "sat-a", 10, "가상우주방송", "해솔 기상위성 첫 관측 영상 전송",
            "해솔 기상위성이 남쪽 바다의 태풍을 촬영해 첫 영상을 전송했다. "
            "기상 관측팀이 영상 수신을 확인했다.",
        ),
        raw_article(
            "sat-b", 13, "가상과학통신", "해솔 기상위성, 첫 태풍 관측 영상 공개",
            "해솔 기상위성이 남쪽 해상 태풍의 첫 관측 영상을 지상으로 보냈다. "
            "관측팀은 영상이 정상적으로 수신됐다고 밝혔다.",
        ),
        raw_article(
            "library", 19, "가상지역일보", "솔내도서관, 오래된 지도 디지털 공개",
            "솔내도서관이 옛 지도와 지명을 찾는 온라인 서비스를 열었다.",
        ),
        raw_article(
            "battery", 22, "가상산업뉴스", "폐배터리에서 니켈 추출 실험",
            "가상 화학공장이 사용 후 배터리에서 니켈을 회수하는 공정을 시험했다.",
        ),
        raw_article("out-of-window", 24),
    ]
    scored: list[tuple[list[News], float]] = []
    embedding_calls = 0
    scoring_code = pipeline.score_clusters.__code__
    embedding_code = pipeline.embed_news.__code__

    def record_results(frame: FrameType, event: str, value: object) -> None:
        nonlocal embedding_calls
        # 실제 함수의 반환값을 관찰해 임베딩 재실행 없이 결과를 보고한다.
        if event == "return" and isinstance(value, list):
            if frame.f_code is scoring_code:
                groups = frame.f_locals["clusters"]
                scored.extend(zip(groups, value, strict=True))
            elif frame.f_code is embedding_code:
                embedding_calls += 1

    mock_collection = patch.object(
        pipeline, "collect_news", return_value=raw_articles
    )
    with mock_collection as collect:
        prior_profile = sys.getprofile()
        start = perf_counter()
        sys.setprofile(record_results)
        try:
            recommendations = pipeline.recommend_news(
                "technology", START_AT, END_AT
            )
        finally:
            sys.setprofile(prior_profile)
        elapsed = perf_counter() - start

    collect.assert_called_once_with("technology", START_AT, END_AT, 10)
    ids = sorted(news.news_id for group, _ in scored for news in group)
    expected_ids = sorted(article["id"] for article in raw_articles[:-1])
    assert ids == expected_ids and embedding_calls == 1
    assert len(recommendations) == min(3, len(scored))

    print(f"군집화 임계값 {SIMILARITY_THRESHOLD:.2f}")
    print(f"수집 {len(raw_articles)}건, 필터 통과 {len(ids)}건, 사건 {len(scored)}개")
    print(f"Ollama 임베딩 호출 {embedding_calls}회, 전체 실행 {elapsed:.3f}초")
    for group, score in scored:
        latest = max(news.published_at for news in group)
        recency = (latest - START_AT) / (END_AT - START_AT)
        names = ", ".join(news.news_id for news in group)
        sources = len({news.source_id for news in group})
        print(
            f"[{names}] 기사 {len(group)}건, 언론사 {sources}곳, "
            f"최근 발행 {latest.isoformat()}, 최신성 {recency:.4f}, 점수 {score:.4f}"
        )
    print("시나리오 기대 군집 [chip-a, chip-b], [sat-a, sat-b], [library], [battery]")
    for rank, news in enumerate(recommendations, start=1):
        print(f"{rank}위 {news.news_id} {news.title}")


if __name__ == "__main__":
    main()
