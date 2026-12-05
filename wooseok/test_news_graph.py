import sys

from unittest.mock import patch

from langgraph.types import Send

from services.verification.news_graph import (
    dispatch_claims,
    aggregate_results_node,
    build_news_graph,
    get_news_graph,
)

from schemas.verification import (
    NewsVerificationResult,
)

from test_nodes import (
    NEWS,
    CLAIM,
    CLAIM_RESULT,
)


NODE_PATH = "services.verification.nodes"
GRAPH_PATH = "services.verification.news_graph"


# 테스트용 주장 3개
CLAIMS = [
    CLAIM.model_copy(
        update={
            "claim_id": f"C{index:03d}",
        }
    )
    for index in range(1, 4)
]


# Mock Claim Subgraph 실행 함수
def mock_claim_invoke(state, **kwargs):

    claim = state["claim"]

    # 테스트용 근거 ID도 주장 ID에 맞게 변경
    evidences = [
        evidence.model_copy(
            update={
                "evidence_id": (
                    f"{claim.claim_id}-E{index:03d}"
                )
            }
        )
        for index, evidence in enumerate(
            CLAIM_RESULT.evidences,
            start=1,
        )
    ]

    claim_result = CLAIM_RESULT.model_copy(
        update={
            "claim_id": claim.claim_id,
            "claim": claim.claim,
            "evidences": evidences,
        }
    )

    return {
        "claim_result": claim_result,
    }


# 1. Graph 컴파일 테스트
def test_compile_news_graph():

    graph = build_news_graph()

    compiled = graph.compile()

    assert compiled is not None

    print("News Graph 컴파일 테스트 통과")


# 2. 주장 분배 테스트
def test_dispatch_claims():

    sends = dispatch_claims({
        "claims": CLAIMS,
    })

    assert isinstance(sends, list)

    assert len(sends) == len(CLAIMS)

    for send, claim in zip(sends, CLAIMS):

        assert isinstance(send, Send)

        assert send.node == "verify_claim"

        assert send.arg["claim"] == claim

    print("동적 주장 분배 테스트 통과")


# 3. 빈 주장 분배 테스트
def test_dispatch_empty_claims():

    result = dispatch_claims({
        "claims": [],
    })

    assert result == "aggregate_results"

    print("빈 주장 분배 테스트 통과")


# 4. 빈 주장 Graph 실행 테스트
def test_empty_news_graph():

    with (
        patch(
            f"{NODE_PATH}.run_claim_extraction",
            return_value=[],
        ),

        patch(
            f"{GRAPH_PATH}.get_claim_graph",
        ) as mock_graph,
    ):

        result = get_news_graph().invoke({
            "news": NEWS,
            "claim_results": [],
        })

        mock_graph.assert_not_called()

    assert result["news_result"].claim_results == []

    print("빈 주장 Graph 실행 테스트 통과")


# 5. 단일 및 복수 주장 Graph 실행
def test_claim_execution():

    for claims in ([CLAIM], CLAIMS):

        with (
            patch(
                f"{NODE_PATH}.run_claim_extraction",
                return_value=claims,
            ),

            patch(
                f"{GRAPH_PATH}.get_claim_graph",
            ) as mock_graph,
        ):

            mock_graph.return_value.invoke.side_effect = (
                mock_claim_invoke
            )

            result = get_news_graph().invoke(
                {
                    "news": NEWS,
                    "claim_results": [],
                },
                config={
                    "max_concurrency": 2,
                },
            )

            assert (
                mock_graph.return_value.invoke.call_count
                == len(claims)
            )

        news_result = result["news_result"]

        assert isinstance(
            news_result,
            NewsVerificationResult,
        )

        assert news_result.news_id == NEWS.news_id

        assert len(news_result.claim_results) == len(claims)

        assert [
            item.claim_id
            for item in news_result.claim_results
        ] == [
            claim.claim_id
            for claim in claims
        ]

        print(
            f"주장 {len(claims)}개 실행 및 취합 테스트 통과"
        )


# 6. 결과 정렬 테스트
def test_aggregate_result_order():

    claim_results = [
        mock_claim_invoke({
            "claim": claim,
        })["claim_result"]
        for claim in reversed(CLAIMS)
    ]

    result = aggregate_results_node({
        "news": NEWS,
        "claims": CLAIMS,
        "claim_results": claim_results,
    })

    actual_ids = [
        item.claim_id
        for item in result["news_result"].claim_results
    ]

    expected_ids = [
        claim.claim_id
        for claim in CLAIMS
    ]

    assert actual_ids == expected_ids

    print("뉴스 검증 결과 정렬 테스트 통과")


# 7. 실제 News Graph 실행
def test_real_news_graph():

    graph = get_news_graph()

    result = graph.invoke(
        {
            "news": NEWS,
            "claim_results": [],
        },
        config={
            "max_concurrency": 2,
        },
    )

    news_result = result["news_result"]

    assert isinstance(
        news_result,
        NewsVerificationResult,
    )

    assert news_result.news_id == NEWS.news_id

    assert (
        len(news_result.claim_results)
        == len(result["claims"])
    )

    print("\n[실제 뉴스 검증 결과]")

    print(
        news_result.model_dump_json(
            indent=2
        )
    )

    print("\n실제 News Graph 테스트 통과")


if __name__ == "__main__":

    test_compile_news_graph()
    test_dispatch_claims()
    test_dispatch_empty_claims()
    test_empty_news_graph()
    test_claim_execution()
    test_aggregate_result_order()

    if "--live" in sys.argv:
        test_real_news_graph()

    print("\n모든 요청된 News Graph 테스트 통과")