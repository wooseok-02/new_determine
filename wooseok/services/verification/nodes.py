from services.verification.state import (
    NewsState,
    ClaimState,
)

from services.verification.claim_extractor import (
    run_claim_extraction,
)

from services.verification.query_generator import (
    run_query_generation,
)

from services.verification.evidence_search import (
    run_evidence_search,
)

from services.verification.evidence_processor import (
    run_evidence_processing,
)

from services.verification.claim_verifier import (
    run_claim_verification,
)

from services.verification.verification_validator import (
    run_verification_validation,
)

from services.verification.result_builder import (
    run_result_building,
)
from schemas.verification import ClaimVerificationResult


# ==========================================
# News Main Graph Node
# ==========================================

# 1. 검증 주장 추출
def claim_extraction_node(state: NewsState) -> dict:

    claims = run_claim_extraction(
        news=state["news"],
    )

    return {
        "claims": claims,
    }


# ==========================================
# Claim Subgraph Nodes
# ==========================================

# 2. 검색 쿼리 생성
def query_generation_node(state: ClaimState) -> dict:

    if state.get("previous_queries"):
        queries = run_query_generation(
            claim=state["claim"], previous_queries=state["previous_queries"],
        )
    else:
        queries = run_query_generation(claim=state["claim"])

    return {
        "queries": queries,
    }


# 3. 외부 근거 검색
def evidence_search_node(state: ClaimState) -> dict:

    raw_results = run_evidence_search(
        queries=state["queries"],
    )

    return {
        "raw_results": raw_results,
    }


# 4. 근거 데이터 정제
def evidence_processing_node(state: ClaimState) -> dict:

    evidences = run_evidence_processing(
        claim_id=state["claim"].claim_id,
        raw_results=state["raw_results"],
    )

    return {
        "evidences": evidences,
    }


# 5. LLM 기반 사실 검증
def claim_verification_node(state: ClaimState) -> dict:

    kwargs = {"claim": state["claim"], "evidences": state["evidences"]}
    if state.get("validation_errors"):
        kwargs["validation_errors"] = state["validation_errors"]
    verification = run_claim_verification(**kwargs)

    return {
        "verification": verification,
    }


# 6. 규칙 기반 유효성 검사
def validation_node(state: ClaimState) -> dict:

    validation_result = run_verification_validation(
        result=state["verification"],
        evidences=state["evidences"],
    )

    result = {"validation_result": validation_result}
    if validation_result.errors:
        result["validation_errors"] = validation_result.errors
    return result


def prepare_research_node(state: ClaimState) -> dict:
    return {
        "search_retry_count": state.get("search_retry_count", 0) + 1,
        "verification_retry_count": 0,
        "validation_errors": [],
        "previous_queries": state.get("previous_queries", []) + [
            query.query for query in state.get("queries", [])
        ],
    }


def prepare_reverification_node(state: ClaimState) -> dict:
    return {"verification_retry_count": state.get("verification_retry_count", 0) + 1}


def unverifiable_result_node(state: ClaimState) -> dict:
    errors = state.get("validation_errors", [])
    reason = "유효한 검증 결과를 얻지 못했습니다."
    if errors:
        reason += " " + "; ".join(errors)
    claim = state["claim"]
    return {"claim_result": ClaimVerificationResult(
        claim_id=claim.claim_id, claim=claim.claim, status="unverified",
        reason=reason, evidences=[],
    )}


# 7. 최종 주장 검증 결과 구성
def result_building_node(state: ClaimState) -> dict:

    claim_result = run_result_building(
        claim=state["claim"],
        verification=state["verification"],
        evidences=state["evidences"],
        validation=state["validation_result"],
    )

    return {
        "claim_result": claim_result,
    }
