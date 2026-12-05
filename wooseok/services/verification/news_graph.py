from functools import lru_cache

from langgraph.graph import StateGraph, START, END
from langgraph.types import Send

from services.verification.state import (
    NewsState,
    ClaimState,
)

from services.verification.nodes import (
    claim_extraction_node,
)

from services.verification.claim_graph import (
    get_claim_graph,
)

from schemas.verification import (
    NewsVerificationResult,
    ClaimVerificationResult,
)
from services.verification.retry_policy import API_RETRY_POLICY


# 1. 추출된 주장을 개별 실행 단위로 분배
def dispatch_claims(
    state: NewsState,
) -> list[Send] | str:

    claims = state["claims"]

    if not claims:
        return "aggregate_results"

    return [
        Send(
            "verify_claim",
            {"claim": claim},
        )
        for claim in claims
    ]


# 2. 개별 Claim Subgraph 실행
def verify_claim_node(state: ClaimState) -> dict:

    try:
        claim_graph = get_claim_graph()
        result = claim_graph.invoke({"claim": state["claim"]})
        claim_result = result["claim_result"]
    except Exception as error:
        claim = state["claim"]
        claim_result = ClaimVerificationResult(
            claim_id=claim.claim_id,
            claim=claim.claim,
            status="unverified",
            reason=f"주장 검증 중 오류가 발생했습니다: {error}",
            evidences=[],
        )

    return {
        "claim_results": [claim_result]
    }


# 3. 뉴스 전체 검증 결과 취합
def aggregate_results_node(
    state: NewsState,
) -> dict:

    claim_results = state.get(
        "claim_results",
        [],
    )

    # 최초 주장 추출 순서대로 결과 정렬
    claim_order = {
        claim.claim_id: index
        for index, claim in enumerate(
            state["claims"]
        )
    }

    sorted_results = sorted(
        claim_results,
        key=lambda result: claim_order[
            result.claim_id
        ],
    )

    news_result = NewsVerificationResult(
        news_id=state["news"].news_id,
        title=state["news"].title,
        claim_results=sorted_results,
    )

    return {
        "news_result": news_result,
    }


# 4. News Main Graph 구성
def build_news_graph():

    graph = StateGraph(NewsState)

    # Node 등록
    graph.add_node(
        "claim_extraction",
        claim_extraction_node,
        retry_policy=API_RETRY_POLICY,
    )

    graph.add_node(
        "verify_claim",
        verify_claim_node,
    )

    graph.add_node(
        "aggregate_results",
        aggregate_results_node,
    )

    # 시작 Edge
    graph.add_edge(
        START,
        "claim_extraction",
    )

    # 동적 분배 및 조건부 실행
    graph.add_conditional_edges(
        "claim_extraction",
        dispatch_claims,
        ["verify_claim", "aggregate_results"],
    )

    # 주장별 검증 완료 후 결과 취합
    graph.add_edge(
        "verify_claim",
        "aggregate_results",
    )

    graph.add_edge(
        "aggregate_results",
        END,
    )

    return graph


# 5. 컴파일된 Graph 재사용
@lru_cache(maxsize=1)
def get_news_graph():

    return build_news_graph().compile()
