"""가상 한국어 뉴스 10건을 로컬 Ollama에 한 번 요청한다."""

from datetime import datetime, timezone
from time import perf_counter
from unittest.mock import patch

import requests

from taegu.core.config import (
    EMBEDDING_DIMENSION,
    EMBEDDING_MODEL,
    EMBEDDING_NUM_CTX,
)
from taegu.recommendation.embedding import NewsEmbeddingError, embed_news
from taegu.schemas.news import News


def main() -> None:
    """실제 배치 임베딩의 건수, 차원, HTTP 요청 횟수와 시간을 확인한다."""
    samples = [
        ("가상 연구소, 반도체 공개", "연구팀이 저전력 추론용 시제품을 공개했다."),
        ("도심 셔틀 시범 운행", "가상 시가 승객 없이 자율주행을 시험했다."),
        ("배터리 재활용 설비 시험", "회수 소재의 순도를 측정하는 장비를 시험했다."),
        ("재난 통신망 점검", "구조대가 위성과 지상 중계 연결을 점검했다."),
        ("과학관에 관측 장비 설치", "시민들이 새 망원경으로 달을 관측했다."),
        ("공공 지도에 음성 안내 도입", "지도 앱이 보행 경로를 음성으로 안내한다."),
        ("스마트 농장에 센서 배치", "온실의 온도와 토양 습도를 기록한다."),
        ("교육용 로봇 설계 공개", "학교가 수업에 쓸 조립형 로봇을 소개했다."),
        ("도서관 문서 검색 개편", "이용자가 디지털 서고를 검색할 수 있게 됐다."),
        ("태양광 발전 예측 시험", "연구팀이 구름의 이동과 발전량을 비교했다."),
    ]
    articles = [
        News(
            news_id=f"demo-{index}",
            category="technology",
            title=title,
            content=content,
            source_id="demo-source",
            source="가상 기술신문",
            published_at=datetime(2026, 12, 5, tzinfo=timezone.utc),
            url=f"https://example.com/embedding-demo/{index}",
        )
        for index, (title, content) in enumerate(samples, start=1)
    ]

    with patch.object(requests, "post", wraps=requests.post) as post:
        start = perf_counter()
        try:
            embeddings = embed_news(articles)
        except NewsEmbeddingError as error:
            raise SystemExit(f"뉴스 임베딩 테스트 실패 ({error})") from None
        elapsed = perf_counter() - start

    if (
        len(articles) != 10
        or len(embeddings) != len(articles)
        or any(len(vector) != EMBEDDING_DIMENSION for vector in embeddings)
        or post.call_count != 1
    ):
        raise SystemExit("뉴스 임베딩 결과 또는 HTTP 요청 횟수가 예상과 다릅니다.")

    print("=== 뉴스 임베딩 테스트 ===")
    print(f"모델: {EMBEDDING_MODEL}")
    print(f"num_ctx 요청값: {EMBEDDING_NUM_CTX}")
    print(f"입력 기사 수: {len(articles)}")
    print(f"생성 벡터 수: {len(embeddings)}")
    print(f"임베딩 차원: {len(embeddings[0])}")
    print(f"HTTP 요청 횟수: {post.call_count}")
    print(f"실행 시간: {elapsed:.3f}초")


if __name__ == "__main__":
    main()
