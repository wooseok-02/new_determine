from schemas.news import News, NewsCategory
from schemas.claims import ExtractedClaims, Claim

from services.verification.claim_extractor import (
    filter_claims,
    assign_claim_ids,
    run_claim_extraction,
    MAX_CLAIMS,
)


def test_filter_claims():

    claims = [
        ExtractedClaims(
            claim="A 기업이 신규 AI 모델을 출시했다."
        ),
        ExtractedClaims(
            claim=" A 기업이 신규 AI 모델을 출시했다. "
        ),
        ExtractedClaims(
            claim="   "
        ),
        ExtractedClaims(
            claim="추론 성능이 2배 향상됐다."
        ),
    ]

    result = filter_claims(claims)

    assert len(result) == 2

    print("주장 필터링 테스트 통과")


def test_assign_claim_ids():

    claims = [
        ExtractedClaims(claim="첫 번째 주장"),
        ExtractedClaims(claim="두 번째 주장"),
        ExtractedClaims(claim="세 번째 주장"),
    ]

    result = assign_claim_ids(claims)

    assert len(result) == 3
    assert result[0].claim_id == "C001"
    assert result[1].claim_id == "C002"
    assert result[2].claim_id == "C003"

    print("주장 ID 부여 테스트 통과")


def test_max_claims():

    claims = [
        ExtractedClaims(claim=f"검증 대상 주장 {i}")
        for i in range(10)
    ]

    result = filter_claims(claims)

    assert len(result) == MAX_CLAIMS

    print("최대 주장 개수 제한 테스트 통과")


def test_run_claim_extraction():

    news = News(
        news_id="N001",
        category=NewsCategory.TECHNOLOGY,
        title="A 기업 신규 AI 모델 출시",
        content=(
            "A 기업은 12월 4일 신규 AI 모델을 출시했다. "
            "해당 모델은 기존 모델 대비 추론 성능이 "
            "2배 향상됐다. "
            "또한 사용 비용은 기존 모델 대비 "
            "30% 감소했다. "
            "전문가들은 해당 모델이 앞으로 "
            "AI 시장을 주도할 것으로 전망했다."
        ),
        source_id="test_source",
        source="테스트 언론사",
        published_at="2026-12-04T09:00:00+09:00",
        url="https://example.com/news/1",
    )

    result = run_claim_extraction(news)

    assert isinstance(result, list)
    assert 0 < len(result) <= MAX_CLAIMS

    assert all(
        isinstance(claim, Claim)
        for claim in result
    )

    claim_ids = [claim.claim_id for claim in result]

    assert len(claim_ids) == len(set(claim_ids))

    print("\n[검증 주장 추출 결과]")

    for claim in result:
        print(claim.model_dump_json(indent=2))

    print("\n주장 추출 파이프라인 테스트 통과")


if __name__ == "__main__":

    test_filter_claims()
    test_assign_claim_ids()
    test_max_claims()
    test_run_claim_extraction()

    print("\n모든 주장 추출 테스트 통과")