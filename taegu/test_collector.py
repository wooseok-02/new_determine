"""실제 GNews API를 한 번 호출해 수집 모듈을 확인한다."""

from datetime import datetime, timedelta, timezone

from taegu.core.config import (
    DEFAULT_COLLECT_LIMIT,
    GNEWS_API_KEY,
    NewsCategory,
)
from taegu.recommendation.collector import NewsCollectionError, collect_news


def main() -> int:
    """최근 24시간의 기술 뉴스를 수집하고 실행 결과를 반환한다."""
    kst = timezone(timedelta(hours=9))
    end_at = datetime.now(kst)
    start_at = end_at - timedelta(hours=24)
    category = NewsCategory.TECHNOLOGY.value

    print("GNews 뉴스 수집 모듈 연결 테스트")
    print(f"카테고리 {category}")
    print(f"수집 시작 시각 (KST) {start_at.isoformat()}")
    print(f"수집 종료 시각 (KST) {end_at.isoformat()}")

    try:
        articles = collect_news(
            category, start_at, end_at, DEFAULT_COLLECT_LIMIT
        )
    except (NewsCollectionError, ValueError) as error:
        print(f"테스트 실패 ({error})")
        return 1

    print(f"실제 수집 기사 개수 {len(articles)}")
    for index, article in enumerate(articles, start=1):
        source = article.get("source")
        if not isinstance(source, dict):
            source = {}
        content = article.get("content")
        content_length = len(content) if isinstance(content, str) else 0

        # 기사 메타데이터와 본문 길이만 표시한다.
        print(f"\n[기사 {index}]")
        for label, value in (
            ("기사 ID", article.get("id")),
            ("기사 제목", article.get("title")),
            ("언론사 ID", source.get("id")),
            ("언론사 이름", source.get("name")),
            ("기사 발행일", article.get("publishedAt")),
            ("원문 URL", article.get("url")),
        ):
            display = value if isinstance(value, str) and value else "-"
            if GNEWS_API_KEY:
                display = display.replace(GNEWS_API_KEY, "[숨김]")
            print(f"{label} {display}")
        print(f"본문 길이 {content_length}자")

    print("테스트 성공")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
