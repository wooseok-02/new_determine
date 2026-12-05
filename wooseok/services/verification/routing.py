from services.verification.retry_policy import MAX_SEARCH_RETRIES, MAX_VERIFICATION_RETRIES
from services.verification.state import ClaimState


def route_evidence(state: ClaimState) -> str:
    if not state.get("evidences") and state.get("search_retry_count", 0) < MAX_SEARCH_RETRIES:
        return "prepare_research"
    return "claim_verification"


def route_validation(state: ClaimState) -> str:
    validation = state["validation_result"]
    if not validation.is_valid:
        if state.get("verification_retry_count", 0) < MAX_VERIFICATION_RETRIES:
            return "prepare_reverification"
        return "unverifiable_result"
    if (state["verification"].status == "unverified"
            and state.get("search_retry_count", 0) < MAX_SEARCH_RETRIES):
        return "prepare_research"
    return "result_building"
