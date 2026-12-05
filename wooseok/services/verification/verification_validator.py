from schemas.evidence import Evidence

from schemas.verification import (
    LLMVerificationResult,
    ValidationResult,
)


VALID_STATUSES = {
    "supported",
    "contradicted",
    "unverified",
}

CITATION_REQUIRED_STATUSES = {
    "supported",
    "contradicted",
}


# 1. 판정 유형 검사
def validate_status(
    result: LLMVerificationResult,
) -> list[str]:

    if result.status not in VALID_STATUSES:
        return [
            f"허용되지 않은 판정 유형: {result.status}"
        ]

    return []


# 2. 판단 이유 검사
def validate_reason(
    result: LLMVerificationResult,
) -> list[str]:

    if not result.reason.strip():
        return ["판단 이유가 비어 있습니다."]

    return []


# 3. 필수 근거 인용 검사
def validate_required_citations(
    result: LLMVerificationResult,
) -> list[str]:

    if (
        result.status in CITATION_REQUIRED_STATUSES
        and not result.evidences
    ):
        return [
            f"{result.status} 판정에는 "
            "최소 하나의 근거가 필요합니다."
        ]

    return []


# 4. 근거 ID 검사
def validate_evidence_ids(
    result: LLMVerificationResult,
    evidence_map: dict[str, Evidence],
) -> list[str]:

    errors = []

    for citation in result.evidences:

        if citation.evidence_id not in evidence_map:

            errors.append(
                f"존재하지 않는 근거 ID: "
                f"{citation.evidence_id}"
            )

    return errors


# 5. 인용문 검사
def validate_quotes(
    result: LLMVerificationResult,
    evidence_map: dict[str, Evidence],
) -> list[str]:

    errors = []

    for citation in result.evidences:

        evidence = evidence_map.get(
            citation.evidence_id
        )

        if evidence is None:
            continue

        quote = citation.quote.strip()

        if not quote:

            errors.append(
                f"인용문이 비어 있습니다: "
                f"{citation.evidence_id}"
            )

            continue

        if quote not in evidence.content:

            errors.append(
                f"인용문이 실제 근거에 존재하지 않습니다: "
                f"{citation.evidence_id}"
            )

    return errors


# 6. 전체 유효성 검사
def run_verification_validation(
    result: LLMVerificationResult,
    evidences: list[Evidence],
) -> ValidationResult:

    evidence_map = {
        evidence.evidence_id: evidence
        for evidence in evidences
    }

    errors = []

    errors.extend(
        validate_status(result)
    )

    errors.extend(
        validate_reason(result)
    )

    errors.extend(
        validate_required_citations(result)
    )

    errors.extend(
        validate_evidence_ids(
            result,
            evidence_map,
        )
    )

    errors.extend(
        validate_quotes(
            result,
            evidence_map,
        )
    )

    return ValidationResult(
        is_valid=not errors,
        errors=errors,
    )