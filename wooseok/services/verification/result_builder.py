from schemas.claims import Claim
from schemas.evidence import Evidence

from schemas.verification import (
    LLMVerificationResult,
    ValidationResult,
    VerifiedEvidence,
    ClaimVerificationResult,
)


# 1. 근거 조회용 Dictionary 생성
def build_evidence_map(
    evidences: list[Evidence],
) -> dict[str, Evidence]:

    return {
        evidence.evidence_id: evidence
        for evidence in evidences
    }


# 2. 인용 정보와 실제 외부 근거 연결
def resolve_citations(
    verification: LLMVerificationResult,
    evidence_map: dict[str, Evidence],
) -> list[VerifiedEvidence]:

    verified_evidences = []

    for citation in verification.evidences:

        evidence = evidence_map.get(
            citation.evidence_id
        )

        if evidence is None:
            raise ValueError(
                f"존재하지 않는 근거 ID: "
                f"{citation.evidence_id}"
            )

        verified_evidence = VerifiedEvidence(
            evidence_id=evidence.evidence_id,
            title=evidence.title,
            url=str(evidence.url),
            source=evidence.source,
            quote=citation.quote.strip(),
        )

        verified_evidences.append(
            verified_evidence
        )

    return verified_evidences


# 3. 개별 주장 최종 검증 결과 구성
def build_claim_result(
    claim: Claim,
    verification: LLMVerificationResult,
    verified_evidences: list[VerifiedEvidence],
) -> ClaimVerificationResult:

    return ClaimVerificationResult(
        claim_id=claim.claim_id,
        claim=claim.claim,
        status=verification.status,
        reason=verification.reason,
        evidences=verified_evidences,
    )


# 4. 최종 결과 구성 전체 실행
def run_result_building(
    claim: Claim,
    verification: LLMVerificationResult,
    evidences: list[Evidence],
    validation: ValidationResult,
) -> ClaimVerificationResult:

    if not validation.is_valid:
        raise ValueError(
            "유효성 검사를 통과하지 못한 결과입니다."
        )

    if any(
        evidence.claim_id != claim.claim_id
        for evidence in evidences
    ):
        raise ValueError(
            "다른 주장의 근거가 포함되어 있습니다."
        )

    evidence_map = build_evidence_map(
        evidences
    )

    verified_evidences = resolve_citations(
        verification,
        evidence_map,
    )

    result = build_claim_result(
        claim,
        verification,
        verified_evidences,
    )

    return result