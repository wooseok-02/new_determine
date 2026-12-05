from schemas.claims import Claim
from schemas.evidence import Evidence

from schemas.verification import (
    EvidenceCitation,
    LLMVerificationResult,
    ValidationResult,
    VerifiedEvidence,
    ClaimVerificationResult,
)

from services.verification.result_builder import (
    build_evidence_map,
    resolve_citations,
    run_result_building,
)

from services.verification.verification_validator import (
    run_verification_validation,
)


# 테스트 데이터 생성
def make_claim() -> Claim:

    return Claim(
        claim_id="C001",
        claim="Python은 1991년에 처음 공개되었다.",
        type="fact",
    )


def make_evidence(
    evidence_id="C001-E001",
    claim_id="C001",
) -> Evidence:

    return Evidence(
        evidence_id=evidence_id,
        claim_id=claim_id,
        title="Python History",
        content="Python was first released in 1991.",
        url="https://example.com/history",
        source="example.com",
        score=0.95,
    )


def make_verification(
    evidence_id="C001-E001",
) -> LLMVerificationResult:

    return LLMVerificationResult(
        status="supported",
        reason="Python의 최초 공개 연도가 확인됩니다.",
        evidences=[
            EvidenceCitation(
                evidence_id=evidence_id,
                quote="Python was first released in 1991.",
            )
        ],
    )


# 1. 근거 Dictionary 생성 테스트
def test_build_evidence_map():

    evidence = make_evidence()

    result = build_evidence_map([evidence])

    assert len(result) == 1

    assert result["C001-E001"] == evidence

    print("근거 Dictionary 생성 테스트 통과")


# 2. 인용 정보 연결 테스트
def test_resolve_citations():

    evidence = make_evidence()

    evidence_map = build_evidence_map(
        [evidence]
    )

    verification = make_verification()

    results = resolve_citations(
        verification,
        evidence_map,
    )

    assert len(results) == 1

    result = results[0]

    assert isinstance(result, VerifiedEvidence)

    assert result.evidence_id == "C001-E001"
    assert result.title == evidence.title
    assert result.url == str(evidence.url)
    assert result.source == evidence.source

    assert result.quote == (
        verification.evidences[0].quote
    )

    print("인용 정보 연결 테스트 통과")


# 3. 인용한 근거만 반환하는지 검사
def test_used_evidences_only():

    evidences = [
        make_evidence("C001-E001"),
        make_evidence("C001-E002"),
    ]

    evidence_map = build_evidence_map(
        evidences
    )

    verification = make_verification(
        "C001-E001"
    )

    results = resolve_citations(
        verification,
        evidence_map,
    )

    assert len(results) == 1

    assert results[0].evidence_id == "C001-E001"

    print("인용된 근거 선별 테스트 통과")


# 4. 존재하지 않는 근거 ID 검사
def test_missing_evidence():

    evidence_map = build_evidence_map(
        [make_evidence()]
    )

    verification = make_verification(
        "C001-E999"
    )

    try:

        resolve_citations(
            verification,
            evidence_map,
        )

    except ValueError as e:

        assert "존재하지 않는 근거 ID" in str(e)

    else:

        raise AssertionError(
            "잘못된 근거 ID가 허용되었습니다."
        )

    print("존재하지 않는 근거 ID 검사 통과")


# 5. 유효성 검사 실패 처리
def test_invalid_validation():

    validation = ValidationResult(
        is_valid=False,
        errors=["잘못된 인용문"],
    )

    try:

        run_result_building(
            claim=make_claim(),
            verification=make_verification(),
            evidences=[make_evidence()],
            validation=validation,
        )

    except ValueError as e:

        assert "유효성 검사" in str(e)

    else:

        raise AssertionError(
            "유효하지 않은 결과가 반환되었습니다."
        )

    print("유효성 검사 실패 처리 통과")


# 6. 다른 주장의 근거 검사
def test_mixed_claim_evidences():

    evidences = [
        make_evidence(),
        make_evidence(
            evidence_id="C002-E001",
            claim_id="C002",
        ),
    ]

    verification = make_verification()

    validation = run_verification_validation(
        verification,
        evidences,
    )

    try:

        run_result_building(
            claim=make_claim(),
            verification=verification,
            evidences=evidences,
            validation=validation,
        )

    except ValueError as e:

        assert "다른 주장" in str(e)

    else:

        raise AssertionError(
            "다른 주장의 근거가 허용되었습니다."
        )

    print("다른 주장 근거 검사 통과")


# 7. 확인 불가 결과 구성
def test_unverified_result():

    verification = LLMVerificationResult(
        status="unverified",
        reason="외부 근거가 부족합니다.",
        evidences=[],
    )

    validation = run_verification_validation(
        verification,
        [],
    )

    result = run_result_building(
        claim=make_claim(),
        verification=verification,
        evidences=[],
        validation=validation,
    )

    assert result.status == "unverified"

    assert result.evidences == []

    print("확인 불가 결과 구성 테스트 통과")


# 8. 전체 최종 결과 구성 테스트
def test_run_result_building():

    claim = make_claim()

    verification = make_verification()

    evidences = [make_evidence()]

    validation = run_verification_validation(
        verification,
        evidences,
    )

    result = run_result_building(
        claim=claim,
        verification=verification,
        evidences=evidences,
        validation=validation,
    )

    assert isinstance(
        result,
        ClaimVerificationResult,
    )

    assert result.claim_id == claim.claim_id

    assert result.claim == claim.claim

    assert result.status == "supported"

    assert len(result.evidences) == 1

    assert result.evidences[0].url == (
        str(evidences[0].url)
    )

    print("\n[최종 주장 검증 결과]")

    print(result.model_dump_json(indent=2))

    print("\n전체 최종 결과 구성 테스트 통과")


if __name__ == "__main__":

    test_build_evidence_map()
    test_resolve_citations()
    test_used_evidences_only()
    test_missing_evidence()
    test_invalid_validation()
    test_mixed_claim_evidences()
    test_unverified_result()
    test_run_result_building()

    print("\n모든 최종 검증 결과 구성 테스트 통과")