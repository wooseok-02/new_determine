import sys

from unittest.mock import patch

from services.verification.claim_graph import (
    build_claim_graph,
    get_claim_graph,
)

# 이전 작업에서 만든 테스트 데이터 재사용
from test_nodes import (
    CLAIM,
    QUERIES,
    RAW_RESULTS,
    EVIDENCES,
    VERIFICATION,
    CLAIM_RESULT,
)


NODE_PATH = "services.verification.nodes"


# 1. Graph 컴파일 테스트
def test_compile_claim_graph():

    graph = build_claim_graph()

    compiled_graph = graph.compile()

    assert compiled_graph is not None

    print("Claim Graph 컴파일 테스트 통과")


# 2. Graph 캐싱 테스트
def test_graph_cache():

    first = get_claim_graph()
    second = get_claim_graph()

    assert first is second

    print("Graph 캐싱 테스트 통과")


# 3. Mock 기반 전체 실행 테스트
def test_mock_claim_graph():

    with (
        patch(
            f"{NODE_PATH}.run_query_generation",
            return_value=QUERIES,
        ) as mock_query,

        patch(
            f"{NODE_PATH}.run_evidence_search",
            return_value=RAW_RESULTS,
        ) as mock_search,

        patch(
            f"{NODE_PATH}.run_claim_verification",
            return_value=VERIFICATION,
        ) as mock_verification,
    ):

        graph = get_claim_graph()

        result = graph.invoke({
            "claim": CLAIM,
        })

        mock_query.assert_called_once_with(
            claim=CLAIM,
        )

        mock_search.assert_called_once_with(
            queries=QUERIES,
        )

        mock_verification.assert_called_once_with(
            claim=CLAIM,
            evidences=result["evidences"],
        )

    # 각 Node의 State 갱신 확인
    assert result["claim"] == CLAIM

    assert result["queries"] == QUERIES

    assert result["raw_results"] == RAW_RESULTS

    assert result["evidences"] == EVIDENCES

    assert result["verification"] == VERIFICATION

    assert result["validation_result"].is_valid

    assert result["claim_result"] == CLAIM_RESULT

    print("\n[최종 주장 검증 결과]")

    print(
        result["claim_result"].model_dump_json(
            indent=2
        )
    )

    print("\nMock 기반 Claim Graph 실행 테스트 통과")


# 4. 실제 Graph 실행 테스트
def test_real_claim_graph():

    graph = get_claim_graph()

    result = graph.invoke({
        "claim": CLAIM,
    })

    assert "claim_result" in result

    assert result["validation_result"].is_valid

    assert (
        result["claim_result"].claim_id
        == CLAIM.claim_id
    )

    print("\n[실제 검색 기반 최종 결과]")

    print(
        result["claim_result"].model_dump_json(
            indent=2
        )
    )

    print("\n실제 Claim Graph 실행 테스트 통과")


if __name__ == "__main__":

    test_compile_claim_graph()
    test_graph_cache()
    test_mock_claim_graph()

    if "--live" in sys.argv:
        test_real_claim_graph()

    print("\n모든 요청된 Claim Graph 테스트 통과")