"""가상 GNews 기사로 단일 및 일괄 정규화 결과를 확인한다."""

import logging

from taegu.recommendation.normalizer import normalize_articles


def main() -> None:
    """정상 기사 3건의 JSON과 실패 기사 3건의 원인을 출력한다."""
    logging.basicConfig(level=logging.WARNING, format="%(message)s")

    article = {
        "id": "article_001",
        "title": "AI 기술 연구 결과 발표",
        "content": "테스트용 뉴스 기사 본문입니다.",
        "source": {"id": "source_001", "name": "테스트언론사"},
        "publishedAt": "2026-12-04T03:04:01Z",
        "url": "https://example.com/news/1",
    }
    missing_content = dict(article, id="article_004")
    del missing_content["content"]
    articles = [
        article,
        dict(
            article,
            id="article_002",
            source={"id": "source_002", "name": "가상기술신문"},
        ),
        dict(
            article, id="article_003", publishedAt="2026-12-04T12:04:01+09:00"
        ),
        missing_content,
        dict(article, id="article_005", source={"name": "테스트언론사"}),
        dict(article, id="article_006", publishedAt="invalid-date"),
    ]

    print(f"전체 입력 기사 수 {len(articles)}", flush=True)
    normalized = normalize_articles(articles, "technology")
    print(f"정규화 성공 기사 수 {len(normalized)}")
    print(f"정규화 실패 기사 수 {len(articles) - len(normalized)}")
    for news in normalized:
        print(news.model_dump_json(indent=2))

    if [news.news_id for news in normalized] != [
        "article_001", "article_002", "article_003",
    ]:
        raise SystemExit("가상 기사 정규화 결과가 기대값과 다릅니다.")


if __name__ == "__main__":
    main()
