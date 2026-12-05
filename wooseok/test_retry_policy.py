from unittest.mock import patch
from types import SimpleNamespace
import requests

from schemas.verification import EvidenceCitation, LLMVerificationResult
from services.verification.claim_graph import get_claim_graph
from services.verification.news_graph import get_news_graph
from services.verification.retry_policy import API_RETRY_POLICY, is_retryable_error
from services.verification.claim_verifier import create_unverifiable_result
from test_nodes import CLAIM, EVIDENCES, NEWS, QUERIES, RAW_RESULTS, VERIFICATION


def run_claim(search_rounds, verification_rounds):
    with (
        patch("services.verification.nodes.run_query_generation", side_effect=search_rounds) as query,
        patch("services.verification.nodes.run_evidence_search", return_value=RAW_RESULTS),
        patch("services.verification.nodes.run_evidence_processing", return_value=EVIDENCES),
        patch("services.verification.nodes.run_claim_verification", side_effect=verification_rounds) as verify,
    ):
        result = get_claim_graph().invoke({"claim": CLAIM})
    return result, query, verify


def test_research_once_after_unverified():
    unknown = LLMVerificationResult(status="unverified", reason="근거 부족", evidences=[])
    result, query, verify = run_claim([QUERIES, QUERIES], [unknown, VERIFICATION])
    assert result["claim_result"].status == "supported"
    assert result["search_retry_count"] == 1
    assert query.call_count == 2
    assert verify.call_count == 2


def test_reverify_twice_per_search_round():
    bad = LLMVerificationResult(status="supported", reason="잘못된 인용", evidences=[EvidenceCitation(evidence_id="missing", quote="wrong")])
    result, query, verify = run_claim([QUERIES], [bad, bad, VERIFICATION])
    assert result["claim_result"].status == "supported"
    assert result["verification_retry_count"] == 2
    assert query.call_count == 1
    assert verify.call_count == 3


def test_invalid_after_retry_limit_is_unverified():
    bad = LLMVerificationResult(status="supported", reason="잘못된 인용", evidences=[EvidenceCitation(evidence_id="missing", quote="wrong")])
    result, _, verify = run_claim([QUERIES], [bad, bad, bad])
    assert result["claim_result"].status == "unverified"
    assert result["claim_result"].evidences == []
    assert verify.call_count == 3


def test_one_claim_failure_does_not_abort_news():
    other = CLAIM.model_copy(update={"claim_id": "C002"})
    with (
        patch("services.verification.nodes.run_claim_extraction", return_value=[CLAIM, other]),
        patch("services.verification.news_graph.get_claim_graph") as graph,
    ):
        def invoke(state):
            if state["claim"].claim_id == "C002":
                raise ValueError("bad input")
            return {"claim_result": result["claim_result"]}
        result, _, _ = run_claim([QUERIES], [VERIFICATION])
        graph.return_value.invoke.side_effect = invoke
        news = get_news_graph().invoke({"news": NEWS})["news_result"]
    assert [item.status for item in news.claim_results] == ["supported", "unverified"]


def test_no_evidence_searches_once_then_returns_unverified():
    with (
        patch("services.verification.nodes.run_query_generation", side_effect=[QUERIES, QUERIES]) as query,
        patch("services.verification.nodes.run_evidence_search", return_value=[]),
        patch("services.verification.nodes.run_evidence_processing", return_value=[]),
        patch("services.verification.nodes.run_claim_verification", return_value=create_unverifiable_result()) as verify,
    ):
        result = get_claim_graph().invoke({"claim": CLAIM})
    assert query.call_count == 2
    assert verify.call_count == 1
    assert result["claim_result"].status == "unverified"


def test_api_retry_policy_has_three_total_attempts():
    assert API_RETRY_POLICY.max_attempts == 3
    assert is_retryable_error(requests.exceptions.Timeout())
    assert is_retryable_error(requests.exceptions.HTTPError(response=SimpleNamespace(status_code=429)))
    assert not is_retryable_error(ValueError("bad input"))


def test_temporary_api_failure_retries_node_twice():
    attempts = 0

    def generate(**kwargs):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise requests.exceptions.Timeout("temporary")
        return QUERIES

    with (
        patch("services.verification.nodes.run_query_generation", side_effect=generate),
        patch("services.verification.nodes.run_evidence_search", return_value=RAW_RESULTS),
        patch("services.verification.nodes.run_evidence_processing", return_value=EVIDENCES),
        patch("services.verification.nodes.run_claim_verification", return_value=VERIFICATION),
    ):
        result = get_claim_graph().invoke({"claim": CLAIM})
    assert attempts == 3
    assert result["claim_result"].status == "supported"


if __name__ == "__main__":
    for name in sorted(name for name in globals() if name.startswith("test_")):
        globals()[name]()
        print(f"{name}: passed")
