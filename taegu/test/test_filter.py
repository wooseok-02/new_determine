"""가상 기사 7건으로 뉴스 필터링 결과를 확인한다."""

import logging
from datetime import datetime, timedelta, timezone

from taegu.core.config import NewsCategory
from taegu.recommendation.filter import filter_news
from taegu.schemas.news import News

START_AT = datetime(2026, 12, 5, 0, tzinfo=timezone.utc)
END_AT = START_AT + timedelta(hours=1)


def sample_news(
    news_id: str,
    *,
    category: NewsCategory = NewsCategory.TECHNOLOGY,
    title: str = "삼성전자 신규 AI 반도체 공개",
    source: str = "가상신문",
    published_at: datetime = START_AT,
    url: str | None = None,
) -> News:
    """실행 테스트와 단위 테스트에 사용할 가상 기사를 만든다."""
    return News(
        news_id=news_id,
        category=category,
        title=title,
        content="테스트용 기사 본문입니다.",
        source_id=f"{source}-id",
        source=source,
        published_at=published_at,
        url=url if url is not None else f"https://example.com/news/{news_id}",
    )


def main() -> None:
    """가상 기사 필터링의 통과 건수와 제외 사유를 출력한다."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    first = sample_news("N001")
    articles = [
        first,
        sample_news(
            "N002", title="삼성 차세대 AI 반도체 발표", source="가상통신사"
        ),
        sample_news("N003", category=NewsCategory.BUSINESS),
        sample_news("N004", published_at=START_AT - timedelta(seconds=1)),
        sample_news("N005", published_at=END_AT),
        sample_news("N001", url="https://example.com/news/another"),
        sample_news("N006", url=first.url),
    ]

    print(f"전체 입력 기사 수 {len(articles)}", flush=True)
    filtered = filter_news(articles, "technology", START_AT, END_AT)
    print(f"필터링 통과 기사 수 {len(filtered)}")
    print(f"제외 기사 수 {len(articles) - len(filtered)}")
    for article in filtered:
        print(f"{article.news_id} {article.title}")

    if [article.news_id for article in filtered] != ["N001", "N002"]:
        raise SystemExit("가상 기사 필터링 결과가 기대값과 다릅니다.")


if __name__ == "__main__":
    main()
