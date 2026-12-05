from schemas.news import News
from schemas.claims import Claim
from schemas.query import SearchQuery

from services.verification.state import (
    NewsState,
    ClaimState,
)


# 1. 뉴스 데이터 생성
news = News(
    news_id="N001",
    category="nation",
    title="A 기업 신규 AI 모델 출시",
    content="A 기업은 신규 AI 모델을 출시했다.",
    source_id="N002",
    source="언론사 A",
    published_at="2026-12-04T09:00:00+09:00",
    url="https://example.com/news/1",
)


# 2. NewsState 초기화
news_state: NewsState = {
    "news": news
}

assert "claims" not in news_state

print("NewsState 초기화 성공")


# 3. 검증 대상 주장 생성
claim1 = Claim(
    claim_id="C001",
    claim="A 기업이 신규 AI 모델을 출시했다.",
)

claim2 = Claim(
    claim_id="C002",
    claim="신규 AI 모델의 성능이 향상됐다.",
)


# 4. NewsState에 주장 추가
news_state["claims"] = [claim1, claim2]

assert len(news_state["claims"]) == 2

print("NewsState 주장 추가 성공")


# 5. 주장별 ClaimState 초기화
claim_state1: ClaimState = {
    "claim": claim1,
    "search_retry_count": 0,
    "verify_retry_count": 0,
    "errors": [],
}

claim_state2: ClaimState = {
    "claim": claim2,
    "search_retry_count": 0,
    "verify_retry_count": 0,
    "errors": [],
}


# 6. 검색 쿼리 추가
claim_state1["queries"] = [
    SearchQuery(
        query="A 기업 AI 모델 공식 출시 발표",
        purpose="support",
    ),
    SearchQuery(
        query="A 기업 AI 모델 출시 관련 정정 보도",
        purpose="refute",
    ),
]

assert len(claim_state1["queries"]) == 2

print("ClaimState 검색 쿼리 추가 성공")


# 7. 첫 번째 주장의 검색 실패 처리
claim_state1["search_retry_count"] += 1
claim_state1["errors"].append("검색 API 호출 실패")


# 8. 주장별 State 독립성 검사
assert claim_state1["search_retry_count"] == 1
assert claim_state2["search_retry_count"] == 0

assert len(claim_state1["errors"]) == 1
assert len(claim_state2["errors"]) == 0

assert "queries" not in claim_state2

print("주장별 State 독립성 검사 성공")


print("\n모든 State 테스트 통과")