from functools import lru_cache

from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from services.verification.state import ClaimState

from services.verification.nodes import (
    query_generation_node,
    evidence_search_node,
    evidence_processing_node,
    claim_verification_node,
    validation_node,
    result_building_node,
    prepare_research_node,
    prepare_reverification_node,
    unverifiable_result_node,
)
from services.verification.retry_policy import API_RETRY_POLICY
from services.verification.routing import route_evidence, route_validation


# 1. Claim Graph 구성
def build_claim_graph():

    graph = StateGraph(ClaimState)

    # Node 등록
    graph.add_node(
        "query_generation",
        query_generation_node,
        retry_policy=API_RETRY_POLICY,
    )

    graph.add_node(
        "evidence_search",
        evidence_search_node,
        retry_policy=API_RETRY_POLICY,
    )

    graph.add_node(
        "evidence_processing",
        evidence_processing_node,
    )

    graph.add_node(
        "claim_verification",
        claim_verification_node,
        retry_policy=API_RETRY_POLICY,
    )

    graph.add_node(
        "validation",
        validation_node,
    )

    graph.add_node(
        "result_building",
        result_building_node,
    )
    graph.add_node("prepare_research", prepare_research_node)
    graph.add_node("prepare_reverification", prepare_reverification_node)
    graph.add_node("unverifiable_result", unverifiable_result_node)

    # Edge 연결
    graph.add_edge(
        START,
        "query_generation",
    )

    graph.add_edge(
        "query_generation",
        "evidence_search",
    )

    graph.add_edge(
        "evidence_search",
        "evidence_processing",
    )

    graph.add_conditional_edges("evidence_processing", route_evidence)
    graph.add_edge("prepare_research", "query_generation")
    graph.add_edge("prepare_reverification", "claim_verification")

    graph.add_edge(
        "claim_verification",
        "validation",
    )

    graph.add_conditional_edges("validation", route_validation)
    graph.add_edge("unverifiable_result", END)

    graph.add_edge(
        "result_building",
        END,
    )

    return graph


# 2. 실행 가능한 Claim Graph 생성
@lru_cache(maxsize=1)  # -> 클래스의 틀만 모든 사용자가 공유하고, 실제 State 객체는 사용자별로 가지고 있음
def get_claim_graph():

    graph = build_claim_graph()

    # 정의된 Graph를 실행 가능한 형태로 변환
    return graph.compile()
